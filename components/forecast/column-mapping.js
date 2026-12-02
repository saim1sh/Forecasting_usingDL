"use client";

import { useState } from "react";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { FIELD_LABELS, REQUIRED_FIELDS } from "@/lib/dataset";

export function ColumnMapping({ dataset, onConfirm, busy }) {
  const [mapping, setMapping] = useState(dataset.mapping || {});
  return (
    <div className="mt-5 rounded-lg border p-4">
      <h3 className="text-sm font-medium">Confirm your columns</h3>
      <p className="mb-4 mt-1 text-sm text-muted-foreground">Some required columns could not be identified. Map them to continue. Dates must use ISO format.</p>
      <div className="grid gap-4 sm:grid-cols-3">
        {REQUIRED_FIELDS.map((field) => <div key={field} className="space-y-2">
          <Label htmlFor={`map-${field}`}>{FIELD_LABELS[field]}</Label>
          <Select value={mapping[field] || ""} disabled={busy} onValueChange={(value) => setMapping((current) => ({ ...current, [field]: value }))}>
            <SelectTrigger id={`map-${field}`} className="w-full"><SelectValue placeholder="Select column" /></SelectTrigger>
            <SelectContent>{dataset.columns.map((column) => <SelectItem key={column} value={column}>{column}</SelectItem>)}</SelectContent>
          </Select>
        </div>)}
      </div>
      <Button className="mt-4" size="sm" disabled={busy || REQUIRED_FIELDS.some((field) => !mapping[field]) || new Set(REQUIRED_FIELDS.map((field) => mapping[field])).size !== REQUIRED_FIELDS.length} onClick={() => onConfirm(mapping)}>Confirm mapping</Button>
    </div>
  );
}
