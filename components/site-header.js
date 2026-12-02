"use client";

import { ChartNoAxesCombined, Heart, History, Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Button } from "@/components/ui/button";

export function SiteHeader() {
  const { resolvedTheme, setTheme } = useTheme();
  const pathname = usePathname();

  return (
    <header className="border-b bg-card">
      <div className="mx-auto flex h-[76px] max-w-5xl items-center justify-between gap-4 px-5 sm:px-8">
        <Link href="/" className="flex items-center gap-3 rounded-sm focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-ring" aria-label="Forecast home">
          <span className="flex size-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <ChartNoAxesCombined className="size-5" aria-hidden="true" />
          </span>
          <span className="hidden text-lg font-semibold tracking-tight sm:inline">Forecast<span className="text-muted-foreground">.</span></span>
          <span className="ml-1 hidden border-l pl-4 text-sm text-muted-foreground lg:block">E-commerce sales</span>
        </Link>
        <div className="flex items-center gap-2 sm:gap-3">
          <nav aria-label="Main navigation" className="flex items-center gap-1">
            {[{ href: "/history", label: "History", Icon: History }, { href: "/saved", label: "Saved", Icon: Heart }].map(({ href, label, Icon }) => (
              <Button key={href} asChild variant={pathname === href ? "secondary" : "ghost"} size="sm" className="gap-2 px-2.5 sm:px-3">
                <Link href={href} aria-current={pathname === href ? "page" : undefined}>
                  <Icon className={`size-4 ${pathname === "/saved" && href === "/saved" ? "fill-current" : ""}`} aria-hidden="true" />
                  {label}
                </Link>
              </Button>
            ))}
          </nav>
          <Button
            variant="outline" size="icon" className="relative size-9"
            onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
            aria-label="Toggle light and dark theme" title="Toggle theme"
          >
            <Sun className="size-4 dark:hidden" aria-hidden="true" />
            <Moon className="hidden size-4 dark:block" aria-hidden="true" />
          </Button>
        </div>
      </div>
    </header>
  );
}
