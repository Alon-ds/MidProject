import { useEffect, useState } from "react";
import { errorMessage } from "../api/client";
import { routinesApi } from "../api/services";
import { RoutinesPanel } from "../components/RoutinesPanel";
import { SavedLocationsPanel } from "../components/SavedLocationsPanel";
import { he } from "../i18n/he";
import type { Routine } from "../types";

export function RoutinesPage() {
  const [routines, setRoutines] = useState<Routine[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    routinesApi
      .list()
      .then(setRoutines)
      .catch((err) => setLoadError(errorMessage(err)));
  }, []);

  return (
    <div className="narrow wide stack">
      <h1>{he.routines.title}</h1>
      <SavedLocationsPanel />
      <RoutinesPanel
        routines={routines}
        onChange={setRoutines}
        picked={null}
        loadError={loadError}
      />
    </div>
  );
}
