import { useEffect, useState } from "react";

/** Browser network hint only, not a backend reachability or device-safety check. */
export function ConnectionStatus442() {
  const [online, setOnline] = useState(() => navigator.onLine);
  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);
  return <div role="status" aria-live="polite" className={online ? "visually-hidden" : "connection442"}>
    {online ? "Browser reports a network connection. Hub availability is checked separately." :
      "Browser reports offline. Existing displayed data may be stale. Do not assume a command succeeded. Reconnect to the private Hub before operating equipment."}
  </div>;
}
