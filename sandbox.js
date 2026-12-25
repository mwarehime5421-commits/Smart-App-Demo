// Limit both standalone launches and restored SMART sessions to the demo issuer.
function sandboxIssuer(url) {
  return typeof url === "string" &&
    /^https:\/\/launch\.smarthealthit\.org\/v\/r4\/(?:sim\/[A-Za-z0-9_-]+\/)?fhir\/?$/.test(url);
}
function checkLaunch() {
  const issuers = new URLSearchParams(location.search).getAll("iss");
  if (issuers.length > 1 || issuers.some(value => !sandboxIssuer(value))) {
    document.querySelector("main").textContent = "Only synthetic records from the SMART Health IT sandbox are supported.";
    throw new Error("Unsupported SMART issuer");
  }
}
