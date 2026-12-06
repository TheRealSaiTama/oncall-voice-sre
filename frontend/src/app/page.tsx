import { IncidentReportConsole } from "@/components/console/incident-report-console";
import { s06LocalPresentationProvider } from "@/lib/presentation/s06-local-provider";

export default function Home() {
  return <IncidentReportConsole state={s06LocalPresentationProvider.getState()} />;
}
