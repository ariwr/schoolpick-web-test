from typing import List, Dict, Set, Tuple, Optional
from sqlalchemy.orm import Session
from app.models.existing_db import (
    LectureBlock, LectureGroup, TeacherTimeOff, 
    SchoolConfiguration, ScheduleMetadata,
    Teacher, Subject
)
import random

import time

class AutoScheduler:
    def __init__(self, db: Session, schedule_id: int, user_id: int):
        self.db = db
        self.schedule_id = schedule_id
        self.user_id = user_id
        self.errors = []
        
        # Load constraints variables
        self.teacher_busy: Set[Tuple[int, str, int]] = set() # (teacher_id, day, period)
        self.class_busy: Set[Tuple[int, int, str, int]] = set() # (grade, class_num, day, period)
        self.room_busy: Set[Tuple[int, str, int]] = set() # (room_id, day, period)
        
        # [New] Track Subject Daily Usage per Class: (grade, class_num, day, subject_id) -> Set[periods]
        from collections import defaultdict
        self.subject_daily_usage: Dict[Tuple[int, int, str, int], Set[int]] = defaultdict(set)
        
        self.valid_days = ["MON", "TUE", "WED", "THU", "FRI"]
        self.valid_periods = list(range(1, 8)) # Default 1-7
        
        self.created_blocks: List[LectureBlock] = []
        self.time_limit = 5.0 # Seconds
        self.start_time = 0.0

    def schedule(self) -> List[LectureBlock]:
        # 1. Initialize State
        self.start_time = time.time()
        
        # [Fix] Idempotency: Clear existing non-fixed blocks for this schedule
        # This prevents "Double-Scheduling" artifacts if the scheduler runs multiple times
        self.db.query(LectureBlock).filter(
            LectureBlock.is_fixed == False,
            LectureBlock.group_id.in_(
                self.db.query(LectureGroup.id).filter(LectureGroup.schedule_id == self.schedule_id)
            )
        ).delete(synchronize_session=False)
        self.db.commit() # Commit deletion immediately

        self._load_configuration()
        self._load_existing_state()
        
        # 2. Identify Tasks (Blocks needed)
        # Find groups that need scheduling (unassigned or partially assigned)
        groups = self._load_groups_to_schedule()
        
        tasks = [] # List of (group, block_index)
        for g in groups:
            # Check how many periods already assigned
            current_count = self.db.query(LectureBlock).filter(LectureBlock.group_id == g.id).count()
            needed = g.total_credits - current_count
            
            if needed > 0:
                for _ in range(needed):
                    tasks.append(g)
        
        # Sort tasks by constraints (Heuristic: Most Constrained First)
        # Groups with fewer remaining possible slots should be scheduled first?
        # Or simpler: Schedule Teacher with most hours first (Teacher Heavy).
        # We can sort by teacher's total load (descending).
        
        # Calculate teacher loads
        teacher_load = {}
        for g in tasks:
            teacher_load[g.teacher_id] = teacher_load.get(g.teacher_id, 0) + 1
            
        # Sort key: 
        # 1. Teacher Load (Desc)
        # 2. Random (to break symmetry)
        random.shuffle(tasks) 
        tasks.sort(key=lambda g: teacher_load.get(g.teacher_id, 0), reverse=True) 
        
        # 3. Solve
        try:
            success = self._backtrack(tasks, 0)
            if not success:
                 print("Warning: Could not find strict full schedule, returning partial.")
        except TimeoutError:
            print(f"Time limit ({self.time_limit}s) reached. Returning partial schedule.")
            
        return self.created_blocks

    def _load_configuration(self):
        config = self.db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == self.user_id).first()
        if config:
            self.valid_periods = list(range(1, config.periods_per_day + 1))
            self.valid_days = ["MON", "TUE", "WED", "THU", "FRI"][:config.days_per_week]

    def _load_existing_state(self):
        # Time Offs
        time_offs = self.db.query(TeacherTimeOff).filter(TeacherTimeOff.user_id == self.user_id).all()
        for to in time_offs:
            self.teacher_busy.add((to.teacher_id, to.day, to.period))
            
        # Existing Blocks (in this schedule)
        # Note: We assume we are filling GAPS. 
        # If we wanted to "Reschedule All", we should delete existing blocks clearly before calling this.
        blocks = self.db.query(LectureBlock).join(LectureGroup).filter(LectureGroup.schedule_id == self.schedule_id).all()
        
        for b in blocks:
            self._mark_busy(b.group, b.day, b.period, b.room_id)

    def _mark_busy(self, group: LectureGroup, day: str, period: int, room_id: Optional[int]):
        self.teacher_busy.add((group.teacher_id, day, period))
        if group.class_num:
            self.class_busy.add((group.grade, group.class_num, day, period))
        
        if room_id:
            self.room_busy.add((room_id, day, period))
            
        if group.class_num:
            self.subject_daily_usage[(group.grade, group.class_num, day, group.subject_id)].add(period)

    def _unmark_busy(self, group: LectureGroup, day: str, period: int, room_id: Optional[int]):
        self.teacher_busy.discard((group.teacher_id, day, period))
        if group.class_num:
            self.class_busy.discard((group.grade, group.class_num, day, period))
        
        if room_id:
            self.room_busy.discard((room_id, day, period))

        if group.class_num:
            key = (group.grade, group.class_num, day, group.subject_id)
            if key in self.subject_daily_usage:
                self.subject_daily_usage[key].discard(period)
                if not self.subject_daily_usage[key]:
                    del self.subject_daily_usage[key]

    def _is_valid(self, group: LectureGroup, day: str, period: int, room_id: Optional[int]) -> bool:
        # Teacher check (TimeOff + Collision)
        if (group.teacher_id, day, period) in self.teacher_busy:
            return False
            
        # Student Class check (Collision)
        if group.class_num:
            if (group.grade, group.class_num, day, period) in self.class_busy:
                return False
                
        # Room check (Collision)
        if room_id:
            if (room_id, day, period) in self.room_busy:
                return False

        # Subject Continuity Check
        # If this subject is already scheduled on this day for this class,
        # the new period MUST be adjacent to existing periods.
        if group.class_num:
            existing_periods = self.subject_daily_usage.get((group.grade, group.class_num, day, group.subject_id))
            if existing_periods:
                # 1. Constraint: Max Daily Hours per Subject (e.g., 2)
                if len(existing_periods) >= 2:
                     return False

                # 2. Constraint: Strict Adjacency (if exists, must be adjacent)
                # Check adjacent (period +/- 1) to ANY existing period
                is_adjacent = any(abs(period - ep) == 1 for ep in existing_periods)
                if not is_adjacent:
                    return False
                
                # 3. Constraint: Max Consecutive Block Size (e.g., 2)
                # If we add this period, do we create a block size > 2?
                # Simplified: Just ensuring we don't already have 2 periods is enough for "Max 2 per day".
                # If we allow 3 per day but max 2 consecutive, we'd need graph check.
                # For now, strict "Max 2 per day" solves "Repeating Subject" effectively.
        
        return True

    def _backtrack(self, tasks: List[LectureGroup], index: int) -> bool:
        if time.time() - self.start_time > self.time_limit:
            raise TimeoutError("Time limit exceeded")
            
        if index >= len(tasks):
            return True
            
        group = tasks[index]
        
        # Try all slots
        slots = [(d, p) for d in self.valid_days for p in self.valid_periods]
        random.shuffle(slots) # Randomness helps avoid getting stuck in same bad branch
        
        # Filter for "required room"
        required_room_id = group.subject.required_facility_id if group.subject else None
                
        for day, period in slots:
            if self._is_valid(group, day, period, required_room_id):
                # Assign
                self._mark_busy(group, day, period, required_room_id)
                new_block = LectureBlock(
                    group_id=group.id,
                    day=day,
                    period=period,
                    room_id=required_room_id,
                    is_fixed=False
                )
                self.created_blocks.append(new_block)
                
                # Recurse
                if self._backtrack(tasks, index + 1):
                    return True
                
                # Backtrack
                self.created_blocks.pop()
                self._unmark_busy(group, day, period, required_room_id)
                
        return False

    def _load_groups_to_schedule(self) -> List[LectureGroup]:
        return self.db.query(LectureGroup).filter(
            LectureGroup.schedule_id == self.schedule_id,
        ).all()
