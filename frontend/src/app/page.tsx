import { ReplayConsole } from "@/components/console/replay-console";
import { s08LocalPresentationProvider } from "@/lib/presentation/s08-local-provider";

export default function Home() {
  return <ReplayConsole state={s08LocalPresentationProvider.getState()} />;
}
