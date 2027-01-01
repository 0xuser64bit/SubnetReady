import type { AuthSpec, Person, RulesCatalog, Sample, Till } from "./types";

async function loadJson<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) {
    throw new Error(`Could not load ${path} (${response.status})`);
  }
  return (await response.json()) as T;
}

export const loadRules = () => loadJson<RulesCatalog>("/catalog/rules.json");
export const loadSamples = () => loadJson<Sample[]>("/catalog/samples.json");
export const loadAuthSpec = () => loadJson<AuthSpec>("/catalog/auth-spec.json");
export const loadTills = () => loadJson<Till[]>("/catalog/tills.json");
export const loadCrew = () => loadJson<Person[]>("/catalog/crew.json");
