import { lazy, Suspense, useEffect } from "react"
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom"
import { AppShell } from "@/components/layout/AppShell"
import { DemoGate } from "@/components/layout/DemoGate"
import { LandingPage } from "@/pages/landing/LandingPage"
import { DoseTrackerProvider } from "@/state/dose-tracker"

// Public pages load without the chart code. Each app page is its own chunk.
// On a shared demo the server sends this one only after the passcode.
const ProposalPage = lazy(() => import("@/pages/proposal/ProposalPage").then((m) => ({ default: m.ProposalPage })))
const DashboardPage = lazy(() => import("@/pages/dashboard/DashboardPage").then((m) => ({ default: m.DashboardPage })))
const CareTeamPage = lazy(() => import("@/pages/care-team/CareTeamPage").then((m) => ({ default: m.CareTeamPage })))
const FamilyPage = lazy(() => import("@/pages/family/FamilyPage").then((m) => ({ default: m.FamilyPage })))
const ProfilePage = lazy(() => import("@/pages/profile/ProfilePage").then((m) => ({ default: m.ProfilePage })))
const GlucosePage = lazy(() => import("@/pages/glucose/GlucosePage").then((m) => ({ default: m.GlucosePage })))
const BloodPressurePage = lazy(() =>
  import("@/pages/blood-pressure/BloodPressurePage").then((m) => ({ default: m.BloodPressurePage })),
)
const IngestPage = lazy(() => import("@/pages/ingest/IngestPage").then((m) => ({ default: m.IngestPage })))
const MedicationsPage = lazy(() =>
  import("@/pages/medications/MedicationsPage").then((m) => ({ default: m.MedicationsPage })),
)
const CalendarPage = lazy(() => import("@/pages/calendar/CalendarPage").then((m) => ({ default: m.CalendarPage })))
const ReportsPage = lazy(() => import("@/pages/reports/ReportsPage").then((m) => ({ default: m.ReportsPage })))
const CompanionPage = lazy(() => import("@/pages/companion/CompanionPage").then((m) => ({ default: m.CompanionPage })))
const DemoPage = lazy(() => import("@/pages/demo/DemoPage").then((m) => ({ default: m.DemoPage })))
const ShowcasePage = lazy(() => import("@/pages/showcase/ShowcasePage").then((m) => ({ default: m.ShowcasePage })))

const APP_PAGES = [
  { path: "/today", title: "Today", element: <DashboardPage /> },
  { path: "/care-team", title: "Care team", element: <CareTeamPage /> },
  { path: "/family", title: "Family update", element: <FamilyPage /> },
  { path: "/profile", title: "Profile", element: <ProfilePage /> },
  { path: "/glucose", title: "Glucose", element: <GlucosePage /> },
  { path: "/blood-pressure", title: "Blood pressure", element: <BloodPressurePage /> },
  { path: "/ingest", title: "Data sources", element: <IngestPage /> },
  { path: "/medications", title: "Medicines", element: <MedicationsPage /> },
  { path: "/calendar", title: "Calendar", element: <CalendarPage /> },
  { path: "/reports", title: "Reports", element: <ReportsPage /> },
  { path: "/companion", title: "Check-ins", element: <CompanionPage /> },
  { path: "/demo", title: "Call console", element: <DemoPage /> },
  { path: "/showcase", title: "Build notes", element: <ShowcasePage /> },
]

const PUBLIC_TITLES: Record<string, string> = {
  "/": "Care Loop: check-in calls that leave a care record",
}

function PageTitle() {
  const { pathname } = useLocation()
  useEffect(() => {
    const page = APP_PAGES.find((item) => item.path === pathname)
    document.title = PUBLIC_TITLES[pathname] ?? (page ? `${page.title} | Care Loop` : "Care Loop")
  }, [pathname])
  return null
}

function PageLoading() {
  return (
    <p role="status" className="text-sm text-muted">
      Loading page.
    </p>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <PageTitle />
      <DoseTrackerProvider>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route
            path="/for-curafamily"
            element={
              <DemoGate>
                <Suspense fallback={<PageLoading />}>
                  <ProposalPage />
                </Suspense>
              </DemoGate>
            }
          />
          <Route
            element={
              <DemoGate>
                <AppShell />
              </DemoGate>
            }
          >
            {APP_PAGES.map((page) => (
              <Route
                key={page.path}
                path={page.path}
                element={
                  <Suspense fallback={<PageLoading />}>
                    <div className="settle-in">{page.element}</div>
                  </Suspense>
                }
              />
            ))}
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </DoseTrackerProvider>
    </BrowserRouter>
  )
}
