"use client"

import * as React from "react"
import { Check, ChevronsUpDown, Search } from "lucide-react"
import { cn } from "@/lib/utils"
import { Button } from "@/components/ui/button"
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { apiClient } from "@/lib/api-client"

// Simple debounce hook if not exists
function useDebounceValue(value: string, delay: number) {
    const [debouncedValue, setDebouncedValue] = React.useState(value);
    React.useEffect(() => {
        const handler = setTimeout(() => {
            setDebouncedValue(value);
        }, delay);
        return () => {
            clearTimeout(handler);
        };
    }, [value, delay]);
    return debouncedValue;
}

interface School {
    standard_code: string
    name: string
    address: string
}

interface SchoolSearchComboboxProps {
    onSelect: (code: string, name: string) => void
}

export function SchoolSearchCombobox({ onSelect }: SchoolSearchComboboxProps) {
    const [open, setOpen] = React.useState(false) // Not using Popover here, embedding in Dialog usually better.
    // Actually Profile Page uses Dialog, so we can embed Command directly or use Popover inside Dialog.
    // Let's use simple Command structure without popover if embedded, OR stick to combobox pattern.
    // Since the user might have many results, Command List inside Dialog content is good.

    const [query, setQuery] = React.useState("")
    const debouncedQuery = useDebounceValue(query, 500)
    const [results, setResults] = React.useState<School[]>([])
    const [loading, setLoading] = React.useState(false)

    React.useEffect(() => {
        async function search() {
            if (!debouncedQuery || debouncedQuery.length < 2) {
                setResults([])
                return
            }

            setLoading(true)
            try {
                const data = await apiClient.get<School[]>(`/api/school-search/search?query=${encodeURIComponent(debouncedQuery)}`)
                setResults(data)
            } catch (e) {
                console.error(e)
                setResults([])
            } finally {
                setLoading(false)
            }
        }

        search()
    }, [debouncedQuery])

    return (
        <Command shouldFilter={false} className="rounded-lg border shadow-md">
            <CommandInput
                placeholder="학교명을 입력하세요 (예: 경기고)"
                value={query}
                onValueChange={setQuery}
            />
            <CommandList>
                {loading && <div className="py-6 text-center text-sm text-muted-foreground">검색 중...</div>}

                {!loading && results.length === 0 && debouncedQuery.length >= 2 && (
                    <div className="py-6 text-center text-sm text-muted-foreground">검색 결과가 없습니다.</div>
                )}

                {!loading && debouncedQuery.length < 2 && (
                    <div className="py-6 text-center text-sm text-muted-foreground">2글자 이상 입력해주세요.</div>
                )}

                <CommandGroup heading="검색 결과">
                    {results.map((school) => (
                        <CommandItem
                            key={school.standard_code}
                            value={school.name}
                            onSelect={() => {
                                onSelect(school.standard_code, school.name)
                            }}
                        >
                            <Check
                                className={cn(
                                    "mr-2 h-4 w-4 opacity-0" // Selection state managed by parent usually
                                )}
                            />
                            <div className="flex flex-col">
                                <span className="font-medium">{school.name}</span>
                                <span className="text-xs text-muted-foreground">{school.address}</span>
                            </div>
                        </CommandItem>
                    ))}
                </CommandGroup>
            </CommandList>
        </Command>
    )
}
