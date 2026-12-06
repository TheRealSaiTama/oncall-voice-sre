import { ConsentConsole } from "@/components/console/consent-console";
import { s04LocalPresentationProvider } from "@/lib/presentation/s04-local-provider";

export default function Home() {
  return <ConsentConsole state={s04LocalPresentationProvider.getState()} />;
}
