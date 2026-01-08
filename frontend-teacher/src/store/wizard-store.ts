import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import {
    SchoolBasicInfo,
    DepartmentInfo,
    SubjectInfo,
    TimeOffSlot,
    BlockGroupDefinition,
    UnassignedCard,
    Teacher // Added Teacher import
} from '@/types/schedule';
import { useScheduleStore } from './schedule-store';
import { api } from '@/lib/api'; // Import API wrapper

interface WizardState {
    // 현재 단계
    currentStep: number;

    // Step 1: 기본 정보
    schoolBasicInfo: SchoolBasicInfo | null;

    // Step 2: 교사/부서
    departments: DepartmentInfo[];

    // Step 3: 교육과정 설계 (과목 시수 + 슬라이싱 + 특별실)
    subjects: SubjectInfo[];

    // Step 4: 제약 조건
    teacherTimeOffs: {
        teacherId: string;
        slots: TimeOffSlot[];
    }[];
    blockGroups: BlockGroupDefinition[];

    // 완료 상태
    wizardCompleted: boolean;

    // Preview Data State (for Data Verification Modal)
    previewData: {
        departments: DepartmentInfo[];
        subjects: SubjectInfo[];
    } | null;

    // 액션
    setCurrentStep: (step: number) => void;

    setPreviewData: (data: { departments: DepartmentInfo[]; subjects: SubjectInfo[] } | null) => void;
    applyPreviewData: () => void;

    nextStep: () => void;
    prevStep: () => void;

    setSchoolBasicInfo: (info: SchoolBasicInfo) => void;

    addDepartment: (dept: DepartmentInfo) => void;
    updateDepartment: (id: string, dept: Partial<DepartmentInfo>) => void;
    removeDepartment: (id: string) => void;

    setSubjects: (subjects: SubjectInfo[]) => void;
    addSubject: (subject: SubjectInfo) => void;
    updateSubject: (id: string, subject: Partial<SubjectInfo>) => void;
    removeSubject: (id: string) => void;

    addTeacherTimeOff: (teacherId: string, slot: TimeOffSlot) => void;
    removeTeacherTimeOff: (teacherId: string, slotIndex: number) => void;

    addBlockGroup: (group: BlockGroupDefinition) => void;
    removeBlockGroup: (id: string) => void;

    generateUnassignedCards: () => void; // Step 5에서 호출
    completeWizard: () => void;
    resetWizard: () => void;

    // Backend Integration
    saveToBackend: () => Promise<void>;
    loadFromBackend: () => Promise<void>;

    // Auto-Populate Logic (Backend-Driven)
    isLoadingData: boolean;
    autoPopulate: (schoolCode: string, schoolName: string) => Promise<void>;
}

// Helper to derive category from name (Simple heuristic)
const deriveCategory = (name: string): any => {
    if (["국어", "문학", "화법", "작문", "언어", "매체"].some(k => name.includes(k))) return "국어";
    if (["수학", "기하", "미적분", "확률", "통계"].some(k => name.includes(k))) return "수학";
    if (["영어", "외국어"].some(k => name.includes(k))) return "영어";
    if (["사회", "역사", "도덕", "윤리", "지리", "과학", "물리", "화학", "생물", "지구"].some(k => name.includes(k))) return "탐구";
    if (["체육", "음악", "미술", "예술"].some(k => name.includes(k))) return "체육예술";
    if (["기술", "가정", "정보", "한문", "교양", "중국어", "일본어"].some(k => name.includes(k))) return "생활교양";
    if (["전문"].some(k => name.includes(k))) return "전문교과";
    return "창체";
};

export const useWizardStore = create<WizardState>()(
    persist(
        (set, get) => ({
            currentStep: 1,
            schoolBasicInfo: null,
            departments: [],
            subjects: [],
            teacherTimeOffs: [],
            blockGroups: [],
            wizardCompleted: false,
            isLoadingData: false,
            previewData: null,

            setCurrentStep: (step) => set({ currentStep: step }),

            setPreviewData: (data) => set({ previewData: data }),
            applyPreviewData: () => set((state) => {
                if (!state.previewData) return {};
                return {
                    departments: state.previewData.departments,
                    subjects: state.previewData.subjects,
                    previewData: null // Clear preview after applying
                };
            }),

            nextStep: () => set((state) => ({ currentStep: Math.min(state.currentStep + 1, 5) })),
            prevStep: () => set((state) => ({ currentStep: Math.max(state.currentStep - 1, 1) })),

            setSchoolBasicInfo: (info) => set({ schoolBasicInfo: info }),

            addDepartment: (dept) => set((state) => ({
                departments: [...state.departments, dept]
            })),

            updateDepartment: (id, updates) => set((state) => ({
                departments: state.departments.map(d => d.id === id ? { ...d, ...updates } : d)
            })),

            removeDepartment: (id) => set((state) => ({
                departments: state.departments.filter(d => d.id !== id)
            })),

            setSubjects: (subjects) => set({ subjects }),
            addSubject: (subject) => set((state) => ({ subjects: [...state.subjects, subject] })),
            updateSubject: (id, updates) => set((state) => ({
                subjects: state.subjects.map(s => s.id === id ? { ...s, ...updates } : s)
            })),
            removeSubject: (id) => set((state) => ({ subjects: state.subjects.filter(s => s.id !== id) })),

            addTeacherTimeOff: (teacherId, slot) => set((state) => {
                const existing = state.teacherTimeOffs.find(t => t.teacherId === teacherId);
                if (existing) {
                    return {
                        teacherTimeOffs: state.teacherTimeOffs.map(t =>
                            t.teacherId === teacherId ? { ...t, slots: [...t.slots, slot] } : t
                        )
                    };
                }
                return { teacherTimeOffs: [...state.teacherTimeOffs, { teacherId, slots: [slot] }] };
            }),

            removeTeacherTimeOff: (teacherId, slotIndex) => set((state) => ({
                teacherTimeOffs: state.teacherTimeOffs.map(t =>
                    t.teacherId === teacherId
                        ? { ...t, slots: t.slots.filter((_, i) => i !== slotIndex) }
                        : t
                )
            })),

            addBlockGroup: (group) => set((state) => ({ blockGroups: [...state.blockGroups, group] })),
            removeBlockGroup: (id) => set((state) => ({ blockGroups: state.blockGroups.filter(g => g.id !== id) })),

            generateUnassignedCards: () => {
                const state = get();
                const { schoolBasicInfo, subjects } = state;

                if (!schoolBasicInfo || !schoolBasicInfo.grades) return;

                const cards: UnassignedCard[] = [];

                // 각 과목에 대해
                subjects.forEach(subject => {
                    // 각 학년에 대해
                    subject.gradeCredits.forEach(({ grade, credits }) => {
                        if (credits === 0) return; // 해당 학년에 배정되지 않음

                        // 해당 학년의 반 수 확인
                        const gradeInfo = schoolBasicInfo.grades.find(g => g.grade === grade);
                        if (!gradeInfo) return;

                        // 슬라이싱 옵션에 따라 카드 생성
                        let cardCredits: number[] = [];
                        if (credits === 4 && subject.slicingOption) {
                            if (subject.slicingOption === '2+2') {
                                cardCredits = [2, 2];
                            } else if (subject.slicingOption === '3+1') {
                                cardCredits = [3, 1];
                            } else {
                                cardCredits = [4];
                            }
                        } else {
                            cardCredits = [credits];
                        }

                        // 각 반마다 카드 생성
                        for (let classNum = 1; classNum <= gradeInfo.classCount; classNum++) {
                            cardCredits.forEach((credit, index) => {
                                cards.push({
                                    id: `${subject.id}-${grade}-${classNum}-${index}-${Date.now()}`,
                                    subjectId: subject.id,
                                    credits: credit,
                                    slicingOption: subject.slicingOption,
                                    originalSubjectId: subject.id,
                                    grade: grade, // 🆕
                                    classNum: classNum, // 🆕
                                });
                            });
                        }
                    });
                });

                // schedule-store에 카드 추가
                useScheduleStore.getState().setUnassignedCards(cards);
            },

            completeWizard: () => set({ wizardCompleted: true }),
            resetWizard: () => set({
                currentStep: 1,
                schoolBasicInfo: null,
                departments: [],
                subjects: [],
                teacherTimeOffs: [],
                blockGroups: [],
                wizardCompleted: false,
                isLoadingData: false // Reset loading
            }),

            autoPopulate: async (schoolCode, schoolName) => {
                set({ isLoadingData: true });
                try {
                    const params = new URLSearchParams({
                        school_code: schoolCode,
                        school_name: schoolName
                    });
                    // FIX: URL matching backend endpoint
                    const response = await api.post<any>(`/api/wizard/auto-populate-full?${params.toString()}`, {});

                    const data = response;
                    if (!data) throw new Error("No data received");

                    // 1. Map Teachers to Departments
                    const rawTeachers = data.teachers || [];
                    const rawDepts = data.departments || [];

                    const newDepts: DepartmentInfo[] = rawDepts.map((d: any, idx: number) => {
                        const deptName = d.name;
                        // Backend: department_name (snake_case from Pydantic)
                        const relatedTeachers = rawTeachers.filter((t: any) => t.department_name === deptName);

                        const mappedTeachers: Teacher[] = relatedTeachers.map((t: any, tIdx: number) => ({
                            id: `auto-t-${idx}-${tIdx}-${Date.now()}`,
                            name: t.name,
                            subjectId: deptName,
                            maxHoursPerWeek: t.max_hours_per_week || 16 // FIX: snake_case from backend
                        }));

                        return {
                            id: `dept-auto-${idx}-${Date.now()}`,
                            name: deptName,
                            category: deriveCategory(deptName),
                            teacherCount: mappedTeachers.length || 1,
                            teachers: mappedTeachers,
                            defaultHours: 16
                        };
                    });

                    // 2. Map Subjects
                    const rawSubjects = data.subjects || [];
                    const newSubjects: SubjectInfo[] = rawSubjects.map((s: any, idx: number) => {
                        // Backend now returns 'sbjt_nm'
                        const sbjtName = s.sbjt_nm || s.name; // Fallback
                        const gradeHours = s.grade_hours || {};
                        return {
                            id: `subj-auto-${idx}-${Date.now()}`,
                            sbjt_nm: sbjtName, // Renamed
                            category: deriveCategory(s.department_name || sbjtName),
                            gradeCredits: [
                                { grade: 1, credits: gradeHours["1"] || 3 },
                                { grade: 2, credits: gradeHours["2"] || 3 },
                                { grade: 3, credits: gradeHours["3"] || 3 }
                            ],
                            slicingOption: undefined
                        };
                    });



                    // Store in Preview Data instead of applying immediately
                    set({
                        previewData: {
                            departments: newDepts,
                            subjects: newSubjects
                        },
                        isLoadingData: false
                    });


                } catch (error) {
                    console.error("Auto populate failed", error);
                    set({ isLoadingData: false });
                    throw error;
                }
            },

            saveToBackend: async () => {
                const state = get();
                if (!state.schoolBasicInfo) return;

                // Flatten Subjects (SubjectInfo -> Backend Subject rows)
                const flattenedSubjects = state.subjects.flatMap(s =>
                    s.gradeCredits.map(gc => ({
                        sbjt_nm: s.sbjt_nm, // Renamed
                        department_name: s.category, // Assuming category matches Dept Name
                        target_grade: gc.grade,
                        credit_hours: gc.credits,
                        required_hours: gc.credits, // Duplicate for backward compat
                        subject_type: "general" // Default
                    }))
                ).filter(s => s.credit_hours > 0);

                // Flatten Teachers with Dept Name
                const flattenedTeachers = state.departments.flatMap(d =>
                    d.teachers.map(t => ({
                        ...t,
                        department_name: d.name,
                        temp_id: t.id // Send frontend string ID as temp_id for resolution
                    }))
                );

                const payload = {
                    school_config: {
                        schul_nm: state.schoolBasicInfo.schul_nm, // Renamed
                        sd_schul_code: state.schoolBasicInfo.sd_schul_code, // New
                        sido_code: state.schoolBasicInfo.sido_code, // New
                        total_grades: state.schoolBasicInfo.totalGrades,
                        periods_per_day: state.schoolBasicInfo.periodsPerDay,
                        days_per_week: state.schoolBasicInfo.daysPerWeek,
                        lunch_period: state.schoolBasicInfo.lunchPeriod,
                        facilities: state.schoolBasicInfo.facilities,
                        grades: state.schoolBasicInfo.grades || [], // Send class counts per grade
                    },
                    departments: state.departments.map(d => ({ name: d.name })),
                    teachers: flattenedTeachers,
                    subjects: flattenedSubjects,
                    teacher_time_offs: state.teacherTimeOffs.flatMap(t =>
                        t.slots.map(s => ({
                            teacher_temp_id: t.teacherId, // Use temp_id (string)
                            teacher_id: undefined, // Let backend resolve
                            day: s.day,
                            period: s.period,
                            reason: s.reason
                        }))
                    ),
                    block_groups: state.blockGroups
                };

                // Re-enabled TimeOff saving
                // payload.teacher_time_offs = [];

                await api.post('/api/wizard/save-all', payload);
                // Optionally reload to get new IDs
                // await get().loadFromBackend(); 
            },

            loadFromBackend: async () => {
                const data = await api.get<any>('/api/wizard/all');

                // Map Backend Response -> Frontend State
                if (data.school_config) {
                    set({ schoolBasicInfo: data.school_config });
                }

                // Departments & Teachers
                // Reconstruct DepartmentInfo[]
                const depts: DepartmentInfo[] = (data.departments || []).map((d: any) => {
                    const deptTeachers = (data.teachers || []).filter((t: any) => t.subjectId === d.name || t.department_id === d.id);
                    // Mapping backend teacher -> frontend Teacher
                    const mappedTeachers: Teacher[] = deptTeachers.map((t: any) => ({
                        id: t.id,
                        name: t.name,
                        subjectId: d.name, // or d.id
                        maxHoursPerWeek: t.maxHoursPerWeek,
                        // ... restore other fields
                    }));

                    return {
                        id: d.id?.toString() || d.name, // Use ID if avail
                        name: d.name,
                        category: d.name, // Simplification
                        teacherCount: mappedTeachers.length,
                        teachers: mappedTeachers,
                        defaultHours: 16
                    };
                });

                // Subjects
                // Group by Name to reconstruct SubjectInfo
                const subjectMap = new Map<string, SubjectInfo>();
                (data.subjects || []).forEach((s: any) => {
                    const sName = s.sbjt_nm || s.name;
                    if (!subjectMap.has(sName)) {
                        subjectMap.set(sName, {
                            id: s.id?.toString(),
                            sbjt_nm: sName,
                            category: s.department_name || "General",
                            gradeCredits: []
                        });
                    }
                    const info = subjectMap.get(sName)!;
                    info.gradeCredits.push({
                        grade: s.target_grade,
                        credits: s.credit_hours
                    });
                });

                set({
                    departments: depts,
                    subjects: Array.from(subjectMap.values()),
                    // TimeOffs and BlockGroups mapping...
                });
            }
        }),
        {
            name: 'wizard-storage'
        }
    )
);
