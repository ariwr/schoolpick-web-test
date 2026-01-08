"use client";

import { useWizardStore } from "@/store/wizard-store";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
// import { ScrollArea } from "@/components/ui/scroll-area"; // Not available
import { Badge } from "@/components/ui/badge";
import { CheckCircle2, AlertCircle } from "lucide-react";

export function DataPreviewModal() {
    const { previewData, setPreviewData, applyPreviewData, isLoadingData } = useWizardStore();

    if (!previewData) return null;

    const departmentCount = previewData.departments.length;
    const subjectCount = previewData.subjects.length;
    const teacherCount = previewData.departments.reduce((sum, d) => sum + d.teachers.length, 0);

    const handleConfirm = () => {
        applyPreviewData();
        // Toast?
    };

    const handleCancel = () => {
        setPreviewData(null);
    };

    return (
        <Dialog open={!!previewData} onOpenChange={(open: boolean) => !open && handleCancel()}>
            <DialogContent className="max-w-2xl">
                <DialogHeader>
                    <DialogTitle className="flex items-center gap-2">
                        <CheckCircle2 className="w-6 h-6 text-green-600" />
                        학교 알리미 데이터 확인
                    </DialogTitle>
                    <DialogDescription>
                        학교 알리미에서 불러온 데이터를 확인하고 적용하세요.
                    </DialogDescription>
                </DialogHeader>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 my-4">
                    {/* Summary Cards */}
                    <div className="bg-slate-50 p-4 rounded-lg border">
                        <h3 className="font-semibold mb-2 flex items-center gap-2">
                            <span className="bg-blue-100 text-blue-700 p-1 rounded">교과군 및 교사</span>
                        </h3>
                        <div className="space-y-1 text-sm text-gray-600">
                            <div className="flex justify-between">
                                <span>교과군(부서):</span>
                                <span className="font-bold text-gray-900">{departmentCount}개</span>
                            </div>
                            <div className="flex justify-between">
                                <span>전체 교사:</span>
                                <span className="font-bold text-gray-900">{teacherCount}명</span>
                            </div>
                        </div>
                    </div>

                    <div className="bg-slate-50 p-4 rounded-lg border">
                        <h3 className="font-semibold mb-2 flex items-center gap-2">
                            <span className="bg-purple-100 text-purple-700 p-1 rounded">교육과정(과목)</span>
                        </h3>
                        <div className="space-y-1 text-sm text-gray-600">
                            <div className="flex justify-between">
                                <span>전체 과목:</span>
                                <span className="font-bold text-gray-900">{subjectCount}개</span>
                            </div>
                            <div className="flex justify-between">
                                <span>1학년 과목:</span>
                                <span className="font-bold text-gray-900">
                                    {previewData.subjects.filter(s => s.gradeCredits.some(g => g.grade === 1 && g.credits > 0)).length}개
                                </span>
                            </div>
                        </div>
                    </div>
                </div>



                <div className="h-[200px] border rounded-md p-4 bg-white overflow-y-auto">
                    <h4 className="text-sm font-semibold mb-2 text-gray-700">데이터 미리보기</h4>
                    <div className="space-y-4">
                        <div>
                            <span className="text-xs font-medium text-gray-500 mb-1 block">교과군 목록</span>
                            <div className="flex flex-wrap gap-1">
                                {previewData.departments.map((d, i) => (
                                    <Badge key={i} variant="outline" className="text-xs">
                                        {d.name} ({d.teachers.length})
                                    </Badge>
                                ))}
                            </div>
                        </div>
                        <div>
                            <span className="text-xs font-medium text-gray-500 mb-1 block">주요 과목 예시</span>
                            <div className="flex flex-wrap gap-1">
                                {previewData.subjects.slice(0, 15).map((s, i) => (
                                    <Badge key={i} variant="secondary" className="text-xs bg-gray-100">
                                        {s.sbjt_nm}
                                    </Badge>
                                ))}
                                {subjectCount > 15 && <span className="text-xs text-gray-400">...외 {subjectCount - 15}개</span>}
                            </div>
                        </div>
                    </div>
                </div>

                {departmentCount === 0 && subjectCount === 0 && (
                    <div className="flex items-center gap-2 text-amber-600 bg-amber-50 p-3 rounded-md border border-amber-200">
                        <AlertCircle className="w-5 h-5" />
                        <span className="text-sm font-medium">불러온 데이터가 없습니다. 학교 코드를 확인해주세요.</span>
                    </div>
                )}

                <DialogFooter className="gap-2 sm:justify-between">
                    <Button variant="outline" onClick={handleCancel}>
                        취소
                    </Button>
                    <Button onClick={handleConfirm} disabled={departmentCount === 0 && subjectCount === 0}>
                        데이터 적용하기
                    </Button>
                </DialogFooter>
            </DialogContent>
        </Dialog >
    );
}
