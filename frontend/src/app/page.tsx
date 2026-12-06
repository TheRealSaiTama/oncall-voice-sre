import { VerifyingConsole } from "@/components/console/verifying-console";
import { s05LocalPresentationProvider } from "@/lib/presentation/s05-local-provider";

export default function Home() {
  return <VerifyingConsole state={s05LocalPresentationProvider.getState()} />;
}
