"use client"

import { useState, useEffect } from "react"
import { useAuthStore } from "@/store/auth-store"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Badge } from "@/components/ui/badge"
import { Separator } from "@/components/ui/separator"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { SchoolSearchCombobox } from "@/components/profile/school-search-combobox"
import { CheckCircle2, School, User, AlertCircle } from "lucide-react"
import { toast } from "sonner"
import { apiClient } from "@/lib/api-client"

export default function ProfilePage() {
    const { user, fetchUser } = useAuthStore()
    const [isSearchOpen, setIsSearchOpen] = useState(false)
    const [isLoading, setIsLoading] = useState(false)

    // Initial load
    useEffect(() => {
        fetchUser()
    }, [])

    const handleSchoolSelect = async (schoolCode: string, schoolName: string) => {
        try {
            setIsLoading(true)
            // 1. Call Update API to set school_code
            await apiClient.put("/api/users/me", {
                school_code: schoolCode,
                school_name: schoolName
            })

            // 2. Refresh user to get full school info (including name/kind)
            const updatedUser = await fetchUser()

            // 3. Trigger Background Sync (Phase 3 Integration)
            if (updatedUser?.school_info) {
                try {
                    // We need to send standard_code, school_name, school_kind_code
                    // These are available in updatedUser.school_info
                    await apiClient.post("/api/school-search/sync-details-direct", {
                        standard_code: updatedUser.school_info.standard_code,
                        school_name: updatedUser.school_info.name,
                        school_kind_code: updatedUser.school_info.schul_knd_code
                    })
                    toast.success("학교 데이터를 동기화했습니다.")
                } catch (syncError) {
                    console.error("Sync failed:", syncError)
                    toast.warning("학교 데이터 동기화에 실패했습니다. (나중에 다시 시도됩니다)")
                }
            }

            setIsSearchOpen(false)
            toast.success("학교 설정이 완료되었습니다!")
        } catch (error) {
            console.error("School Update Error:", error)
            toast.error("학교 정보 업데이트에 실패했습니다.")
        } finally {
            setIsLoading(false)
        }
    }

    if (!user) return <div className="p-8">Loading...</div>

    return (
        <div className="container max-w-4xl mx-auto py-10 space-y-8">
            <div>
                <h2 className="text-3xl font-bold tracking-tight">내 정보</h2>
                <p className="text-muted-foreground">
                    개인정보 및 소속 학교를 관리합니다.
                </p>
            </div>

            <div className="grid gap-6 md:grid-cols-2">
                {/* Profile Card */}
                <Card>
                    <CardHeader>
                        <CardTitle className="flex items-center gap-2">
                            <User className="h-5 w-5" />
                            기본 정보
                        </CardTitle>
                        <CardDescription>계정 기본 정보입니다.</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4">
                        <div className="space-y-2">
                            <Label>이름</Label>
                            <Input value={user.name} disabled />
                        </div>
                        <div className="space-y-2">
                            <Label>이메일</Label>
                            <Input value={user.email} disabled />
                        </div>
                        <div className="space-y-2">
                            <Label>전화번호</Label>
                            <Input value={user.phone || "-"} disabled />
                        </div>
                    </CardContent>
                </Card>

                {/* School Info Card */}
                <Card>
                    <CardHeader>
                        <CardTitle className="flex items-center gap-2">
                            <School className="h-5 w-5" />
                            소속 학교
                        </CardTitle>
                        <CardDescription>재직 중인 학교 정보입니다.</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-6">

                        {user.school_info ? (
                            <div className="flex flex-col items-center justify-center p-6 border rounded-lg bg-slate-50 dark:bg-slate-900/50 space-y-3">
                                <Badge variant="outline" className="text-lg py-1 px-3 border-primary/20 bg-primary/5 text-primary">
                                    {user.school_info.name}
                                </Badge>
                                <div className="flex items-center text-sm text-green-600 gap-1.5">
                                    <CheckCircle2 className="h-4 w-4" />
                                    <span>인증된 교원입니다</span>
                                </div>
                                <p className="text-xs text-muted-foreground text-center">
                                    {user.school_info.address} <br />
                                    ({user.school_info.standard_code})
                                </p>
                            </div>
                        ) : (
                            <div className="flex flex-col items-center justify-center p-6 border border-dashed rounded-lg space-y-3">
                                <AlertCircle className="h-8 w-8 text-yellow-500" />
                                <p className="font-medium text-center">소속 학교가 설정되지 않았습니다.</p>
                                <p className="text-xs text-muted-foreground text-center">
                                    원활한 시간표 생성을 위해<br />학교를 설정해주세요.
                                </p>
                            </div>
                        )}

                        <Dialog open={isSearchOpen} onOpenChange={setIsSearchOpen}>
                            <DialogTrigger asChild>
                                <Button className="w-full" variant={user.school_info ? "outline" : "default"}>
                                    {user.school_info ? "학교 변경하기" : "학교 찾기"}
                                </Button>
                            </DialogTrigger>
                            <DialogContent>
                                <DialogHeader>
                                    <DialogTitle>학교 검색</DialogTitle>
                                    <DialogDescription>
                                        학교알리미에 등록된 학교명을 검색하세요.
                                    </DialogDescription>
                                </DialogHeader>
                                <div className="py-4">
                                    <SchoolSearchCombobox onSelect={handleSchoolSelect} />
                                </div>
                            </DialogContent>
                        </Dialog>

                    </CardContent>
                </Card>
            </div>
        </div>
    )
}
