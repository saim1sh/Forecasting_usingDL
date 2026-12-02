"use client";

import { useState } from "react";
import { CalendarDays } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Calendar } from "@/components/ui/calendar";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Label } from "@/components/ui/label";
import { formatDate, parseDate } from "@/lib/dataset";

function localDate(value) {
  if (!parseDate(value)) return undefined;
  const [year, month, day] = value.split("-").map(Number);
  const date = new Date(0);
  date.setFullYear(year, month - 1, day);
  date.setHours(0, 0, 0, 0);
  return date;
}

function calendarDate(value, fallback, min, max) {
  if (!parseDate(value) || (min && value < min) || (max && value > max)) return localDate(fallback || min || max);
  return localDate(value);
}

export function DateField({ id, label, value, min, max, fallback, disabled, invalid, onChange }) {
  const [open, setOpen] = useState(false);
  const selected = calendarDate(value, fallback, min, max);
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label} <span className="font-normal text-muted-foreground">(optional)</span></Label>
      <div className="flex gap-2">
        <Input
          id={id} type="date" value={value} min={min} max={max} disabled={disabled}
          className="h-10 min-w-0 flex-1 bg-card [&::-webkit-calendar-picker-indicator]:hidden"
          aria-invalid={invalid || undefined} aria-describedby={`date-range-help ${id}-help${invalid ? " date-range-error" : ""}`}
          onChange={(event) => onChange(event.target.value)}
        />
        <Popover open={open && !disabled} onOpenChange={setOpen}>
          <PopoverTrigger asChild>
            <Button type="button" variant="outline" size="icon" disabled={disabled} className="size-10 shrink-0 bg-card" aria-label={`Choose ${label.toLowerCase()} from calendar`}>
              <CalendarDays className="size-4 text-muted-foreground" aria-hidden="true" />
            </Button>
          </PopoverTrigger>
          <PopoverContent className="w-auto p-0" align="end">
            <Calendar key={`${value}-${min}-${max}`} mode="single" selected={selected} defaultMonth={selected}
              startMonth={localDate(min)} endMonth={localDate(max)} captionLayout="dropdown"
              disabled={[...(min ? [{ before: localDate(min) }] : []), ...(max ? [{ after: localDate(max) }] : [])]}
              onSelect={(date) => {
                if (!date) return;
                onChange(`${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`);
                setOpen(false);
              }}
            />
          </PopoverContent>
        </Popover>
      </div>
      <p id={`${id}-help`} className="text-xs text-muted-foreground">{!fallback ? "Available after dataset validation." : !value ? `Defaults to ${formatDate(fallback)}.` : "Type a date or choose from the calendar."}</p>
    </div>
  );
}
