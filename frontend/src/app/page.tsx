import { AbstentionConsole } from "@/components/console/abstention-console";
import { s07LocalPresentationProvider } from "@/lib/presentation/s07-local-provider";

export default function Home() {
  return <AbstentionConsole state={s07LocalPresentationProvider.getState()} />;
}
