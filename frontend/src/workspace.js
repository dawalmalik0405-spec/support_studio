// Mount React only after the browser has accepted the signed session cookie.
// Web Locks also serialize first visits in two tabs on the same origin.
export async function bootstrapWorkspace() {
  const initialize = async () => {
    const response = await fetch(`${import.meta.env.VITE_API_BASE_URL}/workspace/bootstrap`, {
      method: "POST",
      credentials: "include",
    });
    if (!response.ok) throw new Error("Could not initialize the workspace.");
  };

  if (navigator.locks) return navigator.locks.request("support-studio-bootstrap", initialize);
  return initialize();
}
