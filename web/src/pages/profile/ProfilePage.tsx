import type { ReactNode } from "react";
import { KnowledgeCard } from "@/components/knowledge/KnowledgeCard";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/layout/EmptyState";
import { PageHeader } from "@/components/layout/PageHeader";
import { SectionHeading } from "@/components/layout/SectionHeading";
import { demoPatient } from "@/data/demo";
import { MEERA_PATIENT_ID } from "@/lib/phoneLinks";
import { formatDay } from "@/lib/dates";
import { LinkedPhonesSection } from "@/pages/profile/LinkedPhonesSection";

const linkClass =
  "underline decoration-line underline-offset-4 hover:decoration-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sage focus-visible:ring-offset-2 focus-visible:ring-offset-canvas";

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid gap-1 border-b border-line py-4 sm:grid-cols-[11rem_minmax(0,1fr)] sm:items-baseline sm:gap-6">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="min-w-0 text-ink">{children}</dd>
    </div>
  );
}

function telHref(phone: string): string {
  return `tel:${phone.replace(/\s+/g, "")}`;
}

export function ProfilePage() {
  return (
    <div className="flex w-full min-w-0 flex-col gap-10 text-ink">
      <PageHeader
        title={demoPatient.preferredName}
        lede={`${demoPatient.city}. Prefers ${demoPatient.languageLabel}.`}
      />

      <div className="grid items-start gap-10 lg:grid-cols-2">
        <div className="flex flex-col gap-10">
      <section>
        <SectionHeading title="Details" />
        <dl className="mt-3 border-t border-line">
          <Row label="Date of birth">{formatDay(demoPatient.dateOfBirth)}</Row>
          <Row label="Sex">{demoPatient.sex}</Row>
          <Row label="Phone">
            <a className={linkClass} href={telHref(demoPatient.phone)}>
              {demoPatient.phone}
            </a>
          </Row>
          <Row label="Email">
            <a className={linkClass} href={`mailto:${demoPatient.email}`}>
              {demoPatient.email}
            </a>
          </Row>
        </dl>
      </section>
        <section className="flex flex-col gap-4">
          <SectionHeading title="Allergies" />
          {demoPatient.allergies.length === 0 ? (
            <EmptyState title="No allergies recorded in this demo.">
              Known allergies for this chart will be listed here.
            </EmptyState>
          ) : (
            <ul className="flex flex-wrap gap-2">
              {demoPatient.allergies.map((allergy) => (
                <li key={allergy}>
                  <Badge tone="amber">{allergy}</Badge>
                </li>
              ))}
            </ul>
          )}
        </section>
        </div>

        <div className="flex flex-col gap-10">
      <section className="flex flex-col gap-4">
        <SectionHeading title="Diagnosed conditions" />
        {demoPatient.conditions.length === 0 ? (
          <EmptyState title="No diagnosed conditions recorded in this demo.">
            Conditions added to this chart will be listed with the date they were recorded.
          </EmptyState>
        ) : (
          <ul className="border-t border-line">
            {demoPatient.conditions.map((condition) => (
              <li
                key={condition.name}
                className="flex flex-wrap items-baseline justify-between gap-3 border-b border-line py-4"
              >
                <span className="font-medium text-ink">{condition.name}</span>
                <span className="flex flex-wrap items-center gap-2 text-sm text-muted">
                  <span>Since {formatDay(condition.since)}</span>
                  <Badge tone="neutral">{condition.status}</Badge>
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="flex flex-col gap-4">
        <SectionHeading title="Medical history" />
        {demoPatient.history.length === 0 ? (
          <EmptyState title="No medical history recorded in this demo.">
            Earlier notes for this chart will appear here by year.
          </EmptyState>
        ) : (
          <ol className="flex flex-col">
            {demoPatient.history.map((item) => (
              <li
                key={`${item.year}-${item.note}`}
                className="grid grid-cols-[4.5rem_minmax(0,1fr)] gap-4 border-b border-line py-4 first:border-t"
              >
                <span className="font-semibold text-ink tabular-nums">{item.year}</span>
                <p className="text-sm leading-6 text-ink">{item.note}</p>
              </li>
            ))}
          </ol>
        )}
      </section>

        </div>
      </div>

      <div className="grid gap-10 lg:grid-cols-2">
        <section className="flex flex-col gap-4">
          <SectionHeading title="Family contact" />
          <dl className="border-t border-line">
            <Row label="Name">
              <span className="font-semibold">{demoPatient.emergencyContact.name}</span>
            </Row>
            <Row label="Relation">{demoPatient.emergencyContact.relation}</Row>
            <Row label="Phone">
              <a className={linkClass} href={telHref(demoPatient.emergencyContact.phone)}>
                {demoPatient.emergencyContact.phone}
              </a>
            </Row>
          </dl>
        </section>

        <section className="flex flex-col gap-4">
          <SectionHeading title="Treating doctor" />
          <dl className="border-t border-line">
            <Row label="Name">
              <span className="font-semibold">{demoPatient.doctor.name}</span>
            </Row>
            <Row label="Specialty">{demoPatient.doctor.specialty}</Row>
            <Row label="Clinic">{demoPatient.doctor.clinic}</Row>
          </dl>
        </section>
      </div>

      <div className="grid items-start gap-10 lg:grid-cols-2">
      <LinkedPhonesSection patientId={MEERA_PATIENT_ID} patientName={demoPatient.preferredName} />
      <KnowledgeCard patientId={MEERA_PATIENT_ID} />
      </div>
    </div>
  );
}

export default ProfilePage;
