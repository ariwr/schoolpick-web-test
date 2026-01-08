import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Plus, X } from "lucide-react";
import { useWizardStore } from "@/store/wizard-store";
import { TagInput } from "@/components/ui/tag-input";
import { apiClient } from "@/lib/api-client";
import { useAuthStore } from "@/store/auth-store";
import { toast } from "sonner";

export function SchoolBasicInfoStep() {
    const { schoolBasicInfo, setSchoolBasicInfo, nextStep } = useWizardStore();

    const [schoolName, setSchoolName] = useState(schoolBasicInfo?.schul_nm || "고딩픽 고등학교");
    const [grades, setGrades] = useState(schoolBasicInfo?.grades || [
        { grade: 1, classCount: 10 },
        { grade: 2, classCount: 10 },
        { grade: 3, classCount: 10 },
    ]);
    const [periodsPerDay, setPeriodsPerDay] = useState(schoolBasicInfo?.periodsPerDay || 7);
    const [daysPerWeek, setDaysPerWeek] = useState(schoolBasicInfo?.daysPerWeek || 5);
    const [lunchPeriod, setLunchPeriod] = useState(schoolBasicInfo?.lunchPeriod || 4);

    const [facilities, setFacilities] = useState<string[]>(schoolBasicInfo?.facilities || []);
    const { user } = useAuthStore();

    useEffect(() => {
        const fetchCachedData = async () => {
            // Only fetch if available and form is default
            const isDefault = grades.every(g => g.classCount === 10);
            if (user?.school_info?.standard_code && isDefault) {
                try {
                    const params = new URLSearchParams({
                        school_name: user.school_info.name,
                        school_kind_code: user.school_info.schul_knd_code
                    });
                    const data: any = await apiClient.get(`/api/school-search/details/${user.school_info.standard_code}?${params.toString()}`);

                    // Parse Student Count to get Class Counts
                    if (data?.student_count?.length > 0) {
                        const countMap = new Map<number, Set<string>>();
                        data.student_count.forEach((item: any) => {
                            const g = parseInt(item.GRADE);
                            if (!isNaN(g)) {
                                if (!countMap.has(g)) countMap.set(g, new Set());
                                countMap.get(g)?.add(item.CLASS_NM);
                            }
                        });

                        const newGrades = [1, 2, 3].map(g => ({
                            grade: g,
                            classCount: countMap.get(g)?.size || 10
                        }));

                        setGrades(newGrades);
                        toast.success("학교 알리미 데이터로 반 정보를 자동 채웠습니다.");
                    }
                } catch (error) {
                    console.error("Auto-fill error:", error);
                }
            }
        };
        fetchCachedData();
    }, [user]);

    const handleNext = () => {
        setSchoolBasicInfo({
            schul_nm: schoolName, // Renamed key
            sd_schul_code: user?.school_info?.standard_code, // Capture standard code if available
            sido_code: user?.school_info?.atpt_ofcdc_sc_code, // Capture sido code if available
            totalGrades: grades.length,
            periodsPerDay,
            daysPerWeek,
            lunchPeriod,
            grades,
            facilities
        });
        nextStep();
    };

    const updateClassCount = (grade: number, classCount: number) => {
        setGrades(grades.map(g => g.grade === grade ? { ...g, classCount } : g));
    };


    return (
        <div className="space-y-6">
            <div>
                <h2 className="text-2xl font-bold">Step 1: 학급 및 특별실 설정</h2>
                <p className="text-gray-500 mt-1">
                    <span className="font-semibold text-primary">{user?.school_info?.name || schoolName}</span>의 학년별 반 수와 특별실을 설정합니다.
                </p>
            </div>

            <Card>
                <CardHeader>
                    <CardTitle>학년별 반 수 확인</CardTitle>
                    <CardDescription>알리미 데이터 기반으로 자동 설정된 반 개수입니다. 필요 시 수정하세요.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                    {grades.map(({ grade, classCount }) => (
                        <div key={grade} className="flex items-center gap-4">
                            <Label className="w-20">{grade}학년</Label>
                            <Input
                                type="number"
                                min={1}
                                max={20}
                                value={classCount}
                                onChange={(e) => updateClassCount(grade, parseInt(e.target.value) || 1)}
                                className="w-32"
                            />
                            <span className="text-sm text-gray-500">개 반</span>
                        </div>
                    ))}
                </CardContent>
            </Card>

            <Card>
                <CardHeader>
                    <CardTitle>특별실 목록</CardTitle>
                    <CardDescription>
                        특별실 이름을 입력하고 Enter를 누르세요 (예: 음악실, 미술실, 과학실1)
                    </CardDescription>
                </CardHeader>
                <CardContent>
                    <TagInput
                        value={facilities}
                        onChange={setFacilities}
                        placeholder="특별실 이름 입력 후 Enter"
                    />
                </CardContent>
            </Card>

            <div className="flex justify-between">
                <Button variant="outline" disabled>
                    이전
                </Button>
                <Button onClick={handleNext}>
                    다음 단계
                </Button>
            </div>
        </div>
    );
}
