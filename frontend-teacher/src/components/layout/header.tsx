"use client"

import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { useEffect, useState } from "react"
import { cn } from "@/lib/utils"
import { Button } from "@/components/ui/button"
import {
  ClipboardDocumentListIcon,
  ChartBarIcon,
  BookOpenIcon,
  UserGroupIcon,
  ShieldCheckIcon,
  MoonIcon,
  ArrowRightOnRectangleIcon,
  DocumentArrowDownIcon,
  UserCircleIcon,
  UserIcon
} from "@heroicons/react/24/outline"
import LoginRequiredModal from "@/components/auth/LoginRequiredModal"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

// Helper component for user info in dropdown header
const DropdownUserItem = ({ userName }: { userName: string | null }) => (
  <div className="flex items-center justify-start gap-2 p-2">
    <div className="flex flex-col space-y-1 leading-none">
      {userName && <p className="font-medium">{userName}</p>}
      <p className="w-[200px] truncate text-xs text-muted-foreground">
        교사 계정
      </p>
    </div>
  </div>
)

const navigation = [
  { name: "교사 대시보드", href: "/dashboard", icon: UserGroupIcon },
  { name: "세특 작성", href: "/sae-teuk", icon: ClipboardDocumentListIcon },
  { name: "과목 수요 조사", href: "/subject-survey", icon: ChartBarIcon },
  { name: "정독실", href: "/study-room", icon: BookOpenIcon },
  { name: "야자 출첵", href: "/night-study", icon: MoonIcon },
  { name: "세특 점검", href: "/content-filter", icon: ShieldCheckIcon },
  { name: "시간표 생성", href: "/schedule-creation/setup", icon: DocumentArrowDownIcon },

]

export default function Header() {
  const pathname = usePathname()
  const router = useRouter()
  const [isAuthenticated, setIsAuthenticated] = useState(false)
  const [userName, setUserName] = useState<string | null>(null)
  const [mounted, setMounted] = useState(false)
  const [isLoginModalOpen, setIsLoginModalOpen] = useState(false)

  useEffect(() => {
    // 클라이언트에서만 실행되도록 마운트 상태 설정
    setMounted(true)

    // 로그인 상태 확인
    const checkAuth = () => {
      if (typeof window === 'undefined') return

      const token = localStorage.getItem('token')
      const userInfo = localStorage.getItem('userInfo')

      if (token && userInfo) {
        setIsAuthenticated(true)
        try {
          const parsedUser = JSON.parse(userInfo)
          setUserName(parsedUser.name || parsedUser.username || null)
        } catch (error) {
          console.error('사용자 정보 파싱 오류:', error)
        }
      } else {
        setIsAuthenticated(false)
        setUserName(null)
      }
    }

    checkAuth()

    // localStorage 변경 감지를 위한 이벤트 리스너
    const handleStorageChange = () => {
      checkAuth()
    }

    window.addEventListener('storage', handleStorageChange)

    // 커스텀 이벤트로 로그인 상태 변경 감지 (다른 탭이나 컴포넌트에서 발생)
    window.addEventListener('authStateChange', handleStorageChange)

    return () => {
      window.removeEventListener('storage', handleStorageChange)
      window.removeEventListener('authStateChange', handleStorageChange)
    }
  }, [])

  // pathname이 변경될 때마다 인증 상태 다시 확인 (페이지 이동 시)
  useEffect(() => {
    if (typeof window === 'undefined' || !mounted) return

    const token = localStorage.getItem('token')
    const userInfo = localStorage.getItem('userInfo')

    setIsAuthenticated(!!(token && userInfo))
    if (userInfo) {
      try {
        const parsedUser = JSON.parse(userInfo)
        setUserName(parsedUser.name || parsedUser.username || null)
      } catch (error) {
        setUserName(null)
      }
    } else {
      setUserName(null)
    }
  }, [pathname, mounted])

  const handleLogout = async () => {
    // 로그아웃 함수 사용
    const { logout } = await import('@/lib/auth')
    await logout()

    setIsAuthenticated(false)
    setUserName(null)

    router.push('/login')
  }

  return (
    <header className="bg-godding-primary shadow-lg">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex justify-between items-center h-16">
          <div className="flex items-center">
            <Link href="/">
              <div>
                <span className="text-xl font-bold text-white">스쿨픽 교사용</span>
                <p className="text-xs text-white/80">교사들을 위한 통합 관리 플랫폼</p>
              </div>
            </Link>
          </div>

          <nav className="hidden md:flex space-x-2">
            {navigation.map((item) => {
              const isActive = pathname === item.href
              return (
                <Link
                  key={item.name}
                  href={item.href}
                  onClick={(e) => {
                    if (item.href.startsWith("/schedule-creation") && !isAuthenticated) {
                      e.preventDefault();
                      setIsLoginModalOpen(true);
                    }
                  }}
                  className={cn(
                    "flex items-center space-x-2 px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200",
                    isActive
                      ? "bg-white/20 backdrop-blur-sm text-white border border-white/30"
                      : "text-white/90 hover:text-white hover:bg-white/10"
                  )}
                >
                  <item.icon className="w-4 h-4" />
                  <span>{item.name}</span>
                </Link>
              )
            })}
          </nav>

          <div className="flex items-center space-x-3">
            {mounted && isAuthenticated ? (
              <>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button variant="ghost" className="flex items-center space-x-2 text-white hover:bg-white/10 hover:text-white border-0">
                      <span className="font-semibold text-sm hidden sm:inline">
                        {userName}님
                      </span>
                      <div className="h-4 w-px bg-white/30 mx-2" aria-hidden="true" />
                      <UserCircleIcon className="w-5 h-5 text-white/80" />
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end" className="w-56">
                    <DropdownUserItem userName={userName} />
                    <DropdownMenuSeparator />
                    <DropdownMenuItem asChild>
                      <Link href="/profile" className="cursor-pointer">
                        <UserIcon className="mr-2 h-4 w-4" />
                        <span>내 정보</span>
                      </Link>
                    </DropdownMenuItem>
                    <DropdownMenuItem onClick={handleLogout} className="text-red-600 focus:text-red-600 cursor-pointer">
                      <ArrowRightOnRectangleIcon className="mr-2 h-4 w-4" />
                      <span>로그아웃</span>
                    </DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </>
            ) : (
              <Link href="/login">
                <Button
                  variant="ghost"
                  size="sm"
                  className="text-white border border-white hover:bg-white hover:text-godding-primary transition-colors ml-2"
                >
                  로그인
                </Button>
              </Link>
            )}
          </div>
        </div>
      </div>
      <LoginRequiredModal
        isOpen={isLoginModalOpen}
        onConfirm={() => router.push('/login')}
        onCancel={() => setIsLoginModalOpen(false)}
      />
    </header>
  )
}
