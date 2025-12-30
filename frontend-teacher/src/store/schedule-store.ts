import { create } from 'zustand';
import { api } from '@/lib/api';
import { ClassBlock, Conflict, DayOfWeek, Period, Subject, Teacher, UnassignedCard } from '../types/schedule';
import { MOCK_TEACHERS } from "@/data/mock-data";

interface ScheduleState {
    subjects: Subject[];
    teachers: Teacher[];
    blocks: ClassBlock[]; // Flat list of all assigned blocks
    conflicts: Conflict[];
    unassignedCards: UnassignedCard[]; // 미배정 카드 리스트
    activeScheduleId?: number; // Active Backend Schedule ID
    schoolConfig?: {
        schoolName: string;
        totalGrades: number;
        grades: { grade: number; classCount: number }[];
    };

    // Actions
    addSubject: (subject: Subject) => void;
    removeSubject: (id: string) => void;
    addTeacher: (teacher: Teacher) => void;

    // DnD Actions
    addBlock: (subjectId: string, day: DayOfWeek, period: Period, grade: number, classNum: number) => void;
    moveBlock: (blockId: string, toDay: DayOfWeek, toPeriod: Period, grade: number, classNum: number) => void;
    removeBlock: (blockId: string) => void;
    assignTeacherToBlock: (blockId: string, teacherId: string) => void;

    // Validation
    validateSchedule: () => void;

    // API Actions
    fetchSchoolData: () => Promise<void>;
    fetchActiveSchedule: () => Promise<number | null>;
    fetchScheduleState: (scheduleId: number) => Promise<void>;
    createLectureGroupsBatch: (cards: UnassignedCard[]) => Promise<boolean>;
    autoScheduleUnassigned: () => Promise<boolean>; // 🆕 Auto-Scheduler
    // Unassigned Cards Actions
    createUnassignedCard: (subjectId: string, credits: number, grade: number, classNum: number, slicingOption?: '2+2' | '3+1' | '4') => void;
    assignCardToSlot: (cardId: string, day: DayOfWeek, period: Period, grade: number, classNum: number) => void;
    returnCardToUnassigned: (blockId: string) => void;
    setUnassignedCards: (cards: UnassignedCard[]) => void; // wizard-store에서 사용
    createLectureGroupHelper: (card: UnassignedCard) => Promise<number | null>; // Helper for JIT creation
}

// Temporary ID generator
const generateId = () => Math.random().toString(36).substr(2, 9);
const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export const useScheduleStore = create<ScheduleState>((set, get) => ({
    subjects: [], // Initial empty, fetched from API
    teachers: [], // Initial empty, fetched from API
    blocks: [],
    conflicts: [],
    unassignedCards: [], // 미배정 카드 초기 상태
    schoolConfig: undefined,

    addSubject: (subject) => set((state) => ({ subjects: [...state.subjects, subject] })),
    removeSubject: (id) => set((state) => ({ subjects: state.subjects.filter(s => s.id !== id) })),
    addTeacher: (teacher) => set((state) => ({ teachers: [...state.teachers, teacher] })),

    fetchSchoolData: async () => {
        try {
            console.log("Fetching school data...");
            const [teachersData, subjectsData, schoolInfo] = await Promise.all([
                api.get<any[]>('/api/school-data/teachers-detail'),
                api.get<any[]>('/api/school-data/subjects-detail'),
                api.get<any>('/api/school-data/info')
            ]);

            // Set School Config
            if (schoolInfo) {
                set({
                    schoolConfig: {
                        schoolName: schoolInfo.school_name,
                        totalGrades: schoolInfo.total_grades,
                        grades: schoolInfo.grades || []
                    }
                });
            }

            // Transform API data to Frontend format if needed
            const mappedTeachers: Teacher[] = teachersData.map((t: any) => ({
                id: t.id.toString(),
                name: t.name,
                subjectId: t.department_id ? `dept-${t.department_id}` : 'unknown',
                maxHoursPerWeek: t.max_hours_per_week,
                homeroomClass: undefined
            }));

            const mappedSubjects: Subject[] = subjectsData.map((s: any) => ({
                id: s.id.toString(),
                name: s.name,
                category: s.category || '기타',
                requiredHours: s.required_hours,
                color: 'bg-white border-gray-200'
            }));

            if (mappedTeachers.length === 0) {
                console.warn("API returned no teachers.");
                set({ teachers: [] });
            } else {
                set({ teachers: mappedTeachers });
            }

            if (mappedSubjects.length > 0) {
                set({ subjects: mappedSubjects });
            } else {
                console.warn("API returned no subjects.");
                set({ subjects: [] });
            }
        } catch (e) {
            console.error("Failed to fetch school data:", e);
            // Do NOT fallback to mocks, show empty state instead to indicate connection issue
            set({ teachers: [], subjects: [] });
        }
    },

    addBlock: (subjectId, day, period, grade, classNum) => {
        const newBlock: ClassBlock = {
            id: generateId(),
            subjectId,
            day,
            period,
            grade,
            classNum,
        };

        set((state) => {
            const newBlocks = [...state.blocks, newBlock];
            return { blocks: newBlocks };
        });
        get().validateSchedule();
    },

    moveBlock: (blockId, toDay, toPeriod, grade, classNum) => {
        set((state) => ({
            blocks: state.blocks.map(b =>
                b.id === blockId
                    ? { ...b, day: toDay, period: toPeriod, grade, classNum }
                    : b
            )
        }));
        get().validateSchedule();
    },

    removeBlock: (blockId) => {
        set((state) => ({ blocks: state.blocks.filter(b => b.id !== blockId) }));
        get().validateSchedule();
    },

    assignTeacherToBlock: (blockId, teacherId) => {
        set((state) => ({
            blocks: state.blocks.map(b =>
                b.id === blockId ? { ...b, teacherId } : b
            )
        }));
        get().validateSchedule();
    },

    validateSchedule: () => {
        const { blocks, teachers, subjects } = get();
        const conflicts: Conflict[] = [];

        // Simple validation logic placeholder
        // Group by Day-Period
        const slots: Record<string, ClassBlock[]> = {};
        blocks.forEach(b => {
            // For conflict detection, we check collisions globally across all classes?
            // Or maybe just "Teacher Double Booking"
            const key = `${b.day}-${b.period}`;
            if (!slots[key]) slots[key] = [];
            slots[key].push(b);
        });

        // 1. Teacher Double Booking
        // Iterate all blocks, check if same teacher is in different blocks at same time (and not same block)
        // Actually, we can just iterate slots.

        Object.values(slots).forEach(slotBlocks => {
            const teacherCounts: Record<string, number> = {};
            slotBlocks.forEach(b => {
                if (b.teacherId) {
                    teacherCounts[b.teacherId] = (teacherCounts[b.teacherId] || 0) + 1;
                }
            });

            Object.entries(teacherCounts).forEach(([tid, count]) => {
                if (count > 1) {
                    const teacherName = teachers.find(t => t.id === tid)?.name || tid;
                    conflicts.push({
                        id: generateId(),
                        type: 'teacher-double-book',
                        message: `${teacherName} 선생님 중복 배정!`,
                        blockIds: slotBlocks.filter(b => b.teacherId === tid).map(b => b.id)
                    });
                }
            });
        });

        set({ conflicts });
    },

    // Unassigned Cards Actions
    createUnassignedCard: (subjectId, credits, grade, classNum, slicingOption) => {
        const newCard: UnassignedCard = {
            id: generateId(),
            subjectId,
            credits,
            slicingOption,
            originalSubjectId: slicingOption ? subjectId : undefined,
            grade,
            classNum,
        };

        set((state) => ({
            unassignedCards: [...state.unassignedCards, newCard],
        }));
    },

    fetchActiveSchedule: async () => {
        try {
            const data = await api.get<any>('/api/schedule/active');
            set({ activeScheduleId: data.id });
            console.log("Active Schedule Loaded:", data.id, data.name);
            await get().fetchScheduleState(data.id);
            return data.id;
        } catch (e: any) {
            // 404 handled by api wrapper throwing? Need to check.
            // Usually api wrapper throws. We catch.
            console.warn("No active schedule found. Creating default...");
            try {
                const newData = await api.post<any>('/api/schedule/metadata', {
                    name: '2025-1학기 기본',
                    semester: '2025-1',
                    is_active: true
                });
                set({ activeScheduleId: newData.id });
                return newData.id;
            } catch (createErr) {
                console.error("Failed to create default schedule:", createErr);
            }
        }
        return null;
    },

    fetchScheduleState: async (scheduleId: number) => {
        try {
            const [groups, blocks] = await Promise.all([
                api.get<any[]>(`/api/schedule/groups?schedule_id=${scheduleId}`),
                api.get<any[]>(`/api/schedule/blocks?schedule_id=${scheduleId}`)
            ]);

            // 1. Map Blocks
            const mappedBlocks: ClassBlock[] = blocks.map((b: any) => ({
                id: b.id.toString(),
                subjectId: 'unknown',
                day: b.day,
                period: b.period,
                grade: 0,
                classNum: 0,
                groupId: b.group_id
            }));

            // 2. Map Groups (Unassigned + Context for Blocks)
            const mappedUnassigned: UnassignedCard[] = [];
            const groupMap = new Map<number, any>();

            groups.forEach((g: any) => {
                groupMap.set(g.id, g);

                const assignedCount = blocks.filter((b: any) => b.group_id === g.id).length;
                const remaining = g.total_credits - assignedCount;

                if (remaining > 0) {
                    mappedUnassigned.push({
                        id: `group-${g.id}-rem`, // Virtual ID
                        groupId: g.id,
                        subjectId: g.subject_id.toString(),
                        credits: remaining,
                        grade: g.grade,
                        classNum: g.class_num,
                        slicingOption: g.slicing_option as any
                    });
                }
            });

            // 3. Hydrate Blocks with Group Info
            const hydratedBlocks = mappedBlocks.map(b => {
                const g = groupMap.get(b.groupId!);
                if (g) {
                    return {
                        ...b,
                        subjectId: g.subject_id.toString(),
                        teacherId: g.teacher_id.toString(), // Fix: Populate teacherId from Group
                        grade: g.grade,
                        classNum: g.class_num,
                    };
                }
                return b;
            });

            set({
                blocks: hydratedBlocks,
                unassignedCards: mappedUnassigned
            });
            get().validateSchedule();
            console.log("Schedule State Synced:", hydratedBlocks.length, "blocks", mappedUnassigned.length, "cards");
        } catch (e) {
            console.error("Failed to load schedule state:", e);
        }
    },

    // API Integration: Create Lecture Group (Backend)
    // In real app, this should be called when Wizard finishes.
    createLectureGroupHelper: async (card: UnassignedCard) => {
        const { activeScheduleId } = get();
        if (!activeScheduleId) {
            console.error("No active schedule ID found! Cannot create Lecture Group.");
            return null;
        }

        try {
            const body = {
                schedule_id: activeScheduleId,
                subject_id: parseInt(card.subjectId.replace(/\D/g, '')) || 1,
                teacher_id: 1, // Default mock teacher
                grade: card.grade,
                class_num: card.classNum,
                total_credits: card.credits,
                slicing_option: card.slicingOption,
            };
            const data = await api.post<any>('/api/schedule/groups', body);
            console.log("Lecture Group Created:", data);
            return data.id;
        } catch (e) {
            console.error("Failed to create lecture group:", e);
        }
        return null;
    },

    // 🆕 Batch Creation for Wizard (Optimized)
    createLectureGroupsBatch: async (cards: UnassignedCard[]) => {
        const { activeScheduleId } = get();
        if (!activeScheduleId) return false;

        try {
            const payload = {
                schedule_id: activeScheduleId,
                groups: cards.map(card => ({
                    subject_id: parseInt(card.subjectId.replace(/\D/g, '')) || 1,
                    teacher_id: 1, // Mock or resolve real ID if possible
                    grade: card.grade,
                    class_num: card.classNum,
                    total_credits: card.credits,
                    slicing_option: card.slicingOption,
                }))
            };

            await api.post('/api/schedule/groups/batch', payload);
            await get().fetchScheduleState(activeScheduleId);
            return true;
        } catch (e) {
            console.error("Batch creation failed:", e);
            return false;
        }
    },

    autoScheduleUnassigned: async () => {
        const { activeScheduleId } = get();
        if (!activeScheduleId) return false;

        try {
            console.log("Requesting Auto-Schedule...");
            const newBlocks = await api.post<any[]>(`/api/schedule/${activeScheduleId}/auto-schedule`, {});
            console.log("Auto-Schedule Success:", newBlocks.length, "blocks created");
            await get().fetchScheduleState(activeScheduleId);
            return true;
        } catch (e: any) {
            console.error("Auto-Schedule Failed:", e);
            alert(`자동 배정 실패: ${e.message || '알 수 없는 오류'}`);
            return false;
        }
    },

    assignCardToSlot: async (cardId, day, period, grade, classNum) => {
        const { unassignedCards, blocks } = get();
        const card = unassignedCards.find((c) => c.id === cardId);
        if (!card) return;

        // 1. Ensure Group ID exists (Sync process)
        // Since our mock cards don't have DB IDs yet, we attempt to create one on the fly for TESTING.
        let groupId = card.groupId;
        if (!groupId) {
            // Check if we already have a block for this "logical" group?
            // Or assume Wizard should have created it.
            // If JIT creation is needed:
            const newGroupId = await get().createLectureGroupHelper(card);
            if (newGroupId) groupId = newGroupId;
            if (!groupId) {
                console.warn("Backend sync failed, falling back to local only mode.");
                // We proceed locally anyway to avoid UI freezing
            }
        }

        // 2. Call Backend Validation & Save
        let isBackendValid = true;
        if (groupId) {
            try {
                const blockBody = {
                    group_id: groupId,
                    day,
                    period,
                    is_fixed: false
                };
                await api.post('/api/schedule/blocks', blockBody);
                // If success, we update local store below
            } catch (e: any) {
                console.error("Failed to save block to backend:", e);
                if (e.message && e.message.includes('Validation Failed')) {
                    alert(`[배정 불가] ${e.message}`);
                    return;
                }
            }
        }

        // 3. Update Frontend Store (Optimistic or Confirmed)
        // ... rest of logic

        // 3. Update Frontend Store (Optimistic or Confirmed)
        const newBlock: ClassBlock = {
            id: generateId(),
            subjectId: card.subjectId,
            day,
            period,
            grade,
            classNum,
            groupId, // Store the linked ID
        };

        set((state) => ({
            blocks: [...state.blocks, newBlock],
            unassignedCards: state.unassignedCards.filter((c) => c.id !== cardId),
        }));

        get().validateSchedule(); // Local basic check
    },

    returnCardToUnassigned: (blockId) => {
        const block = get().blocks.find((b) => b.id === blockId);
        if (!block) return;

        // Create an unassigned card from the block
        const newCard: UnassignedCard = {
            id: generateId(),
            subjectId: block.subjectId,
            credits: 1,
            grade: block.grade,
            classNum: block.classNum,
        };

        set((state) => ({
            unassignedCards: [...state.unassignedCards, newCard],
            blocks: state.blocks.filter((b) => b.id !== blockId),
        }));

        get().validateSchedule();
    },

    // wizard-store에서 사용
    setUnassignedCards: (cards) => set({ unassignedCards: cards }),
}));
