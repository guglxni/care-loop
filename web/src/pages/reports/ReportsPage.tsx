import { FlaskConical, Pill, type LucideIcon } from "lucide-react";
import { useId, useState, type ChangeEvent, type FormEvent } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/field";
import { ExportChart } from "@/components/reports/ExportChart";
import { EmptyState } from "@/components/layout/EmptyState";
import { PageHeader } from "@/components/layout/PageHeader";
import { documents } from "@/data/demo";
import { formatDay } from "@/lib/dates";

type DocumentKind = "prescription" | "lab_report";
type LocalDocument = {
  id: string;
  name: string;
  kind: DocumentKind;
  sizeLabel: string;
};

const KIND_LABEL: Record<DocumentKind, string> = {
  prescription: "Prescription",
  lab_report: "Lab report",
};

const KIND_ICON: Record<DocumentKind, LucideIcon> = {
  prescription: Pill,
  lab_report: FlaskConical,
};

function isKind(value: string): value is DocumentKind {
  return value === "prescription" || value === "lab_report";
}

const history = documents
  .slice()
  .sort((a, b) => b.uploadedAt.localeCompare(a.uploadedAt));

export function ReportsPage() {
  const kindId = useId();
  const fileId = useId();
  const helpId = useId();
  const [kind, setKind] = useState<DocumentKind>("prescription");
  const [fileName, setFileName] = useState<string | null>(null);
  const [inputKey, setInputKey] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [localDocs, setLocalDocs] = useState<LocalDocument[]>([]);

  function onFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    setFileName(file ? file.name : null);
    setError(null);
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!fileName) {
      setError("Choose a file before adding it to the list.");
      return;
    }
    setLocalDocs((current) => [
      {
        id: `local-${current.length + 1}-${fileName}`,
        name: fileName,
        kind,
        sizeLabel: "not saved",
      },
      ...current,
    ]);
    setFileName(null);
    setError(null);
    setInputKey((key) => key + 1);
  }

  const rows = [
    ...localDocs.map((item) => ({ ...item, date: "This tab only" })),
    ...history.map((item) => ({ ...item, date: formatDay(item.uploadedAt) })),
  ];

  return (
    <div className="flex w-full min-w-0 flex-col gap-8 text-ink">
      <PageHeader title="Reports" lede="Prescriptions and lab reports, newest first. Files cannot be opened in this demo." />
      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_19rem]">
        {rows.length === 0 ? (
          <EmptyState title="No documents yet.">Add a prescription or lab report to list it here.</EmptyState>
        ) : (
          <Card>
            <ul aria-label="Documents" className="divide-y divide-line">
              {rows.map((document) => {
                const Icon = KIND_ICON[document.kind];
                return (
                  <li key={document.id} className="flex items-center gap-4 px-5 py-4 md:px-6">
                    <Icon aria-hidden="true" className="size-5 shrink-0 text-muted" strokeWidth={1.9} />
                    <div className="min-w-0 flex-1">
                      <p className="font-semibold break-words">{document.name}</p>
                      <p className="text-sm text-muted">
                        {document.date}, {document.sizeLabel}
                      </p>
                    </div>
                    <Badge tone="neutral">{KIND_LABEL[document.kind]}</Badge>
                  </li>
                );
              })}
            </ul>
          </Card>
        )}
        <div className="flex flex-col gap-6">
        <ExportChart />
        <Card>
          <CardHeader>
            <CardTitle>Add a document</CardTitle>
          </CardHeader>
          <CardContent>
            <form className="flex flex-col gap-4" onSubmit={onSubmit}>
              <div className="flex flex-col gap-2">
                <Label htmlFor={kindId}>Document kind</Label>
                <Select
                  id={kindId}
                  value={kind}
                  onChange={(event) => {
                    if (isKind(event.target.value)) setKind(event.target.value);
                  }}
                >
                  <option value="prescription">Prescription</option>
                  <option value="lab_report">Lab report</option>
                </Select>
              </div>
              <div className="flex flex-col gap-2">
                <Label htmlFor={fileId}>File</Label>
                <Input
                  key={inputKey}
                  id={fileId}
                  type="file"
                  accept=".pdf,application/pdf,image/*"
                  aria-describedby={helpId}
                  className="h-auto py-2 file:mr-3 file:min-h-10 file:rounded-md file:border-0 file:bg-sage-soft file:px-3 file:py-2 file:text-sm file:font-medium file:text-sage"
                  onChange={onFile}
                />
                <p id={helpId} className="text-sm text-muted">
                  Only the name is listed. The file is not uploaded or stored.
                </p>
              </div>
              {error ? (
                <p role="alert" className="text-sm text-amber">
                  {error}
                </p>
              ) : null}
              <Button type="submit" className="min-h-10 self-start">
                Add to list
              </Button>
            </form>
          </CardContent>
        </Card>
        </div>
      </div>
    </div>
  );
}
