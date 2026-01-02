from typing import List, Dict, Set, Tuple, Optional, Any
from sqlalchemy.orm import Session
from app.models.existing_db import (
    LectureBlock, LectureGroup, TeacherTimeOff, 
    SchoolConfiguration, ScheduleMetadata,
    Teacher, Subject
)
import random
import time
import copy
from collections import defaultdict

class AutoScheduler:
    def __init__(self, db: Session, schedule_id: int, user_id: int):
        self.db = db
        self.schedule_id = schedule_id
        self.user_id = user_id
        
        # Load constraints variables
        # Fixed/Busy maps: Used for static checking O(1)
        self.teacher_busy: Set[Tuple[int, str, int]] = set() # (teacher_id, day, period)
        self.class_busy: Set[Tuple[int, int, str, int]] = set() # (grade, class_num, day, period)
        self.room_busy: Set[Tuple[int, str, int]] = set() # (room_id, day, period)
        
        # Subject constraints state
        # (grade, class_num, day, subject_id) -> Set[periods]
        self.subject_daily_usage: Dict[Tuple[int, int, str, int], Set[int]] = defaultdict(set)
        
        self.valid_days = ["MON", "TUE", "WED", "THU", "FRI"]
        self.valid_periods = list(range(1, 8)) # Default 1-7 (Will update from config)
        
        self.created_blocks: List[LectureBlock] = []
        self.time_limit = 30.0 # Standardize to 30s as per goal
        self.start_time = 0.0

        # CSP State
        # Map: group_id -> List of valid (day, period) slots
        self.domains: Dict[int, List[Tuple[str, int]]] = {} 
        self.neighbors: Dict[int, Set[int]] = defaultdict(set) # group_id -> set of conflicting group_ids
        self.all_groups: Dict[int, LectureGroup] = {}
        
    def schedule(self) -> List[LectureBlock]:
        # 1. Initialize State
        self.start_time = time.time()
        
        # Cleanup partials for Idempotency
        self.db.query(LectureBlock).filter(
            LectureBlock.is_fixed == False,
            LectureBlock.group_id.in_(
                self.db.query(LectureGroup.id).filter(LectureGroup.schedule_id == self.schedule_id)
            )
        ).delete(synchronize_session=False)
        self.db.commit()

        self._load_configuration()
        self._load_existing_state() # Loads fixed blocks and time-offs into *_busy sets
        
        # 2. Load Tasks (Groups to schedule)
        # Groups are the "Variables" in CSP
        raw_groups = self._load_groups_to_schedule()
        
        # Expand groups into individual Period Tasks? 
        # No, LectureGroup usually means "Class X Subject Y Total Z hours".
        # We need to schedule Z *blocks* for this group.
        # This maps better to: Each "Block" is a variable.
        # BUT, to keep it simple & match previous logic:
        # We will split LectureGroup into "sub-tasks" if needed, OR
        # better: The CSP variables are (Group, index).
        # Let's create a list of "Task Items" to be assigned.
        
        tasks = []
        for g in raw_groups:
            self.all_groups[g.id] = g
            # Check previously assigned (fixed) blocks
            current_count = self.db.query(LectureBlock).filter(LectureBlock.group_id == g.id).count()
            needed = g.total_credits - current_count
            for i in range(needed):
                # We treat each hour as a distinct variable ID like "101_0", "101_1"
                # But to save memory, we can just track them as objects.
                tasks.append(g) # We will pop from this list or manage state?
        
        # Actually, pure CSP usually pre-defines variables.
        # Let's keep the Recursive Backtracking structure but use MRV on the *list of unassigned groups*.
        # We need to track HOW MANY more slots each group needs.
        self.remaining_credits = {g.id: (g.total_credits - 
             self.db.query(LectureBlock).filter(LectureBlock.group_id == g.id).count()) 
             for g in raw_groups}
        
        # Filter out done groups
        active_group_ids = [gid for gid, rem in self.remaining_credits.items() if rem > 0]
        
        # 3. Build Neighbors (Constraint Graph)
        # Neighbors = Groups that share Teacher OR Class
        print("   🔨 Building Constraint Graph...")
        for i in active_group_ids:
            g_i = self.all_groups[i]
            for j in active_group_ids:
                if i == j: continue
                g_j = self.all_groups[j]
                
                # Conflict condition: Same Teacher or Same Class
                if (g_i.teacher_id == g_j.teacher_id) or \
                   (g_i.grade == g_j.grade and g_i.class_num == g_j.class_num):
                    self.neighbors[i].add(j)
        
        # 4. Initialize Domains
        # Every group starts with ALL slots, minus static constraints (Busy sets)
        print("   🔍 Initializing Domains...")
        print(f"   [DEBUG] Teacher Busy Size: {len(self.teacher_busy)}")
        # sample busy
        if self.teacher_busy:
            print(f"   [DEBUG] Sample Busy: {list(self.teacher_busy)[0]}")
            
        all_slots = [(d, p) for d in self.valid_days for p in self.valid_periods]
        
        for gid in active_group_ids:
            group = self.all_groups[gid]
            req_room = group.subject.required_facility_id if group.subject else None
            
            valid_slots = []
            for d, p in all_slots:
                if self._is_statically_valid(group, d, p, req_room):
                    valid_slots.append((d, p))
            
            self.domains[gid] = valid_slots
            # Shuffle domain to add randomness (avoid bias)
            random.shuffle(self.domains[gid])
            
            # debug_msg = f"Group {gid} (Teacher {group.teacher_id}) Domain Size: {len(valid_slots)}"
            # print(f"   [DEBUG] {debug_msg}")
            
            # with open("debug_info.txt", "a", encoding="utf-8") as df:
            #     df.write(f"Teacher Busy Size: {len(self.teacher_busy)}\n")
            #     if self.teacher_busy:
            #        df.write(f"Sample Busy: {list(self.teacher_busy)[0]}\n")
            #     df.write(f"{debug_msg}\n")
                
            if len(valid_slots) == 0:
                 pass # print(f"   [DEBUG] Group {gid} has NO valid slots! Check Constraints.")

        # 5. Solve (CSP Backtracking)
        print("   🧩 Starting Solver (MRV + Forward Checking)...")
        
        schedule_stack = []
        
        if self._solve(schedule_stack):
            print("   ✅ Solution Found!")
            # Persist to DB
            self.db.bulk_save_objects(self.created_blocks)
            self.db.commit()
        else:
            print("   ⚠️  No Full Solution Found (Partial Saved)")
            # Partial save? Maybe or maybe not. 
            # For now, save what we have for debugging/partial results.
            self.db.bulk_save_objects(self.created_blocks)
            self.db.commit()

        return self.created_blocks

    def _solve(self, schedule_stack) -> bool:
        # Check Timeout
        if time.time() - self.start_time > self.time_limit:
            return False

        # 1. Goal Test
        candidate = None
        min_domain_size = float('inf')
        
        pending_groups = [g_id for g_id, rem in self.remaining_credits.items() if rem > 0]
        
        if not pending_groups:
            return True # All Done!
            
        # MRV Heuristic
        for g_id in pending_groups:
            d_size = len(self.domains[g_id])
            if d_size == 0:
                return False 
            if d_size < min_domain_size:
                min_domain_size = d_size
                candidate = g_id
        
        if candidate is None:
            return True

        group = self.all_groups[candidate]
        req_room = group.subject.required_facility_id if group.subject else None
        
        for day, period in self.domains[candidate]:
            # Dynamic Check: Adjacency / Max Daily
            if not self._is_dynamically_valid(group, day, period):
                # with open("debug_info.txt", "a", encoding="utf-8") as df:
                #     df.write(f"[Rejection] G{group.id} {day} {period} Dynamic Fail\n")
                continue
                
            # 3. Assign
            # Mark busy
            self._mark_busy(group, day, period, req_room)
            self.remaining_credits[candidate] -= 1
            
            # with open("debug_info.txt", "a", encoding="utf-8") as df:
            #     df.write(f"[Assign] G{group.id} {day} {period} Remaining: {self.remaining_credits[candidate]}\n")
            
            new_block = LectureBlock(
                group_id=group.id, day=day, period=period, 
                room_id=req_room, is_fixed=False
            )
            self.created_blocks.append(new_block)
            
            # Forward Checking: Prune neighbors
            # ... (unchanged)
            # We must remove (day, period) from all neighbors' domains
            pruned_history = [] # List of (neighbor_id, val)
            viable = True
            
            for neighbor_id in self.neighbors[candidate]:
                if self.remaining_credits[neighbor_id] > 0: # Only care if they need slots
                    # If neighbor has this slot in domain, remove it
                    # Note: List removal is O(N). Set is O(1). 
                    # But for N=35, List is fine.
                    try:
                        # Value-based removal
                        # Optimization: Check if present first? 
                        # domains is list of tuples.
                        if (day, period) in self.domains[neighbor_id]:
                             self.domains[neighbor_id].remove((day, period))
                             pruned_history.append((neighbor_id, (day, period)))
                             
                             # Empty Domain Check!
                             if not self.domains[neighbor_id]:
                                 viable = False
                                 break
                    except ValueError:
                        pass # Not in domain
            
            if viable:
                # 4. Recurse
                if self._solve(schedule_stack):
                    return True
            
            # 5. Backtrack (Undo Assignment & Forward Checking)
            # Undo Pruning
            for n_id, val in pruned_history:
                self.domains[n_id].append(val)
                # Ideally keep sorted or shuffled? Order implies preference? 
                # Just append is fine for validity.
            
            self._unmark_busy(group, day, period, req_room)
            self.remaining_credits[candidate] += 1
            self.created_blocks.pop()
            
        return False

    def _is_statically_valid(self, group: LectureGroup, day: str, period: int, room_id: Optional[int]) -> bool:
        # Check static busy sets (TimeOffs, Fixed Blocks)
        if (group.teacher_id, day, period) in self.teacher_busy: return False
        if group.class_num and (group.grade, group.class_num, day, period) in self.class_busy: return False
        if room_id and (room_id, day, period) in self.room_busy: return False
        return True

    def _is_dynamically_valid(self, group: LectureGroup, day: str, period: int) -> bool:
        # Check Subject Constraints (Max 2 per day, Adjacency)
        # These depend on *currently assigned blocks* in the recursion stack
        if group.class_num:
            existing_periods = self.subject_daily_usage.get((group.grade, group.class_num, day, group.subject_id))
            if existing_periods:
                # Constraint 1: Max 2 per day
                if len(existing_periods) >= 2:
                    return False
                
                # Constraint 2: Adjacency (Must be +/- 1 of ANY existing)
                # Typically, if 1 exists, new one must touch it.
                is_adjacent = any(abs(period - ep) == 1 for ep in existing_periods)
                if not is_adjacent:
                    return False
        return True

    def _mark_busy(self, group: LectureGroup, day: str, period: int, room_id: Optional[int]):
        # We don't add to global busy sets for *dynamic* assignment checking inside domains/neighbors,
        # BUT we DO need them for `_is_dynamically_valid` (subject usage) check using subject_daily_usage.
        # Wait, neighbors check handles conflicts. 
        # Why update busy sets? To support `subject_daily_usage` tracking? YES.
        
        # CSP "Neighbors" logic handles Teacher/Class collisions.
        # But we still update these for consistency if needed, or just subject_usage.
        
        # Update subject usage
        if group.class_num:
            self.subject_daily_usage[(group.grade, group.class_num, day, group.subject_id)].add(period)

    def _unmark_busy(self, group: LectureGroup, day: str, period: int, room_id: Optional[int]):
        if group.class_num:
            key = (group.grade, group.class_num, day, group.subject_id)
            if key in self.subject_daily_usage:
                self.subject_daily_usage[key].discard(period)
                if not self.subject_daily_usage[key]:
                    del self.subject_daily_usage[key]

    def _load_configuration(self):
        config = self.db.query(SchoolConfiguration).filter(SchoolConfiguration.user_id == self.user_id).first()
        if config:
            self.valid_periods = list(range(1, config.periods_per_day + 1))
            self.valid_days = ["MON", "TUE", "WED", "THU", "FRI"][:config.days_per_week]

    def _load_existing_state(self):
        # Time Offs -> Static Busy
        time_offs = self.db.query(TeacherTimeOff).filter(TeacherTimeOff.user_id == self.user_id).all()
        for to in time_offs:
            self.teacher_busy.add((to.teacher_id, to.day, to.period))
            
        # Existing Blocks (Fixed/Pre-assigned) -> Static Busy
        blocks = self.db.query(LectureBlock).join(LectureGroup).filter(LectureGroup.schedule_id == self.schedule_id).all()
        for b in blocks:
            # Add to busy sets so _is_statically_valid returns False
            self.teacher_busy.add((b.group.teacher_id, b.day, b.period))
            if b.group.class_num:
                self.class_busy.add((b.group.grade, b.group.class_num, b.day, b.period))
            if b.room_id:
                self.room_busy.add((b.room_id, b.day, b.period))
            
            # Also update subject usage for dynamic checks
            if b.group.class_num:
                self.subject_daily_usage[(b.group.grade, b.group.class_num, b.day, b.group.subject_id)].add(b.period)

    def _load_groups_to_schedule(self) -> List[LectureGroup]:
        return self.db.query(LectureGroup).filter(
            LectureGroup.schedule_id == self.schedule_id,
        ).all()
