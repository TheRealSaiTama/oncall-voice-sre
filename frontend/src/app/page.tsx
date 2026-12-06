import { InvestigatingConsole } from "@/components/console/investigating-console";
import { s03LocalPresentationProvider } from "@/lib/presentation/s03-local-provider";

export default function Home() {
  return <InvestigatingConsole state={s03LocalPresentationProvider.getState()} />;
}
