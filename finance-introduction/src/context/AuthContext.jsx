// The introduction page is public and lives on digidaraaibusiness.com, so it
// never has the app's login state -- always show the signed-out version.
export function useAuth() {
  return { user: null, initializing: false };
}
