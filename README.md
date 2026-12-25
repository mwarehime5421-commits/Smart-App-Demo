# My Health Passport

Your health, your choice, your control.

Synthetic demonstration only. Never use real patient data or rely on this portal for clinical or emergency decisions.

A patient-facing SMART on FHIR app for GitHub Pages. The patient signs in against the SMART Health IT R4 sandbox. The app builds an International Patient Summary from that record and can create a SMART Health Link for it.

## Try the NKA demo

Choose **Try NKA demo** on the welcome screen to open Morgan Demo without signing in. This fictional record exists only in memory. It contains an explicit SNOMED CT 716186003 allergy entry and a sample height for testing selective sharing. No sandbox record is read or modified in this mode.

Select NKA in the privacy center to preview or print it under Allergies. To check exclusion, clear the selection and choose only Height. Creating a link sends the selected encrypted document to the public demo service. **Exit demo** leaves the local record without clearing a separate SMART session. Existing links remain usable.

## Using the portal

- The dashboard shows the latest available measurements. Trends plot up to 12 dated measurements in the same recorded unit, with a text list in UTC. A graph needs at least two different timestamps. Comparators and missing units are excluded. Blood pressure uses panel components or matching pairs taken at the same time.
- The emergency card shows up to three loaded entries per category. The records section lists the loaded summary page, including historical medication requests. Missing information is never a negative clinical finding.
- Choose categories in the privacy center. The preview and encrypted export use the same FHIR document. Print summary uses the selected information without uploading it or printing a QR code. Printed records contain identifiers and should be kept private. Clear all to reset the selection.
- Only the light or dark theme preference is saved by the portal across visits. SMART session storage remains managed by the SMART client. The demo accepts only the SMART Health IT R4 sandbox issuer. Use exclusively synthetic patients within the sandbox.

## Files

| File | Purpose |
| --- | --- |
| `index.html` | App home and OAuth redirect target. Shows an International Patient Summary and can create a SMART Health Link. |
| `launch.html` | Patient standalone launch. Calls `FHIR.oauth2.authorize()`. |
| `passport.css`, `passport.js` | Responsive layout, theme, accessible trends, preview and print view. |
| `sandbox.js` | Checks launch and restored session issuers. |
| `health.html` | Static hosting smoke check. |
| `.nojekyll` | Serves the files as-is on GitHub Pages. |
| `README.md` | Publishing instructions and how to sign in. |

## Publish and verify

1. Put these files, including `.nojekyll`, at the root of a GitHub project repository and push them to `main`.
2. In **Settings → Pages → Build and deployment**, select **Deploy from a branch**, then **main** and **/(root)**. Save.
3. After deployment, open `launch.html` and sign in as a patient. The app opens `index.html` and shows the summary sections. Select one or more clinical sections. **Create health link** encrypts the selection, hosts it on the public [SHL demo API](https://api.vaxx.link), and shows a QR code you can scan right away.

| Page | Default GitHub Pages URL |
| --- | --- |
| App, after sign-in | `https://<owner>.github.io/<repo>/` |
| Health check | `https://<owner>.github.io/<repo>/health.html` |
| Patient sign-in | `https://<owner>.github.io/<repo>/launch.html` |

These URLs assume a project site with the default domain. A repository named `<owner>.github.io` publishes at `https://<owner>.github.io/`, with the file paths directly under that root. [GitHub Pages setup](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)

## Patient sign-in

`launch.html` starts a standalone launch at the [SMART Health IT R4 sandbox](https://launch.smarthealthit.org/). The scope includes `patient/Patient.read` plus the summary resources (AllergyIntolerance, Condition, MedicationRequest, Immunization, Observation). The sandbox does not implement `Patient/$summary`, so `index.html` assembles the [International Patient Summary](https://hl7.org/fhir/uv/ips/) in the browser. **Create health link** encrypts a custom FHIR document containing the selected sections and hosts it on the public [SHL demo API](https://api.vaxx.link), then builds a [SMART Health Link](https://hl7.org/fhir/uv/smart-health-cards-and-links/links-specification.html) you can scan in the [viewer](https://viewer.tcpdev.org/). [HL7 SMART App Launch](https://hl7.org/fhir/smart-app-launch/app-launch.html)

## Choosing what to share

All choices start unchecked. Select all checks available items. Clear all resets the selection. A change removes the displayed link and QR code. Earlier links remain usable by anyone who has them. Use sandbox data only.

- Height, blood pressure, HDL and LDL use the same latest measurements as Recent results. A pressure reading can be a panel or two measurements taken at the same time.
- Medical conditions, allergies, medications and immunizations use the loaded summary page (requested count 20 per type). NKA requires an explicit No Known Allergies entry without a conflicting allergy or a next page of allergy records. The Allergies section shows “Allergy status unknown” when information is missing. Documented allergies take priority over conflicting NKA entries. Explicit NKA is optional and shared as SNOMED CT 716186003 only when selected.
- Other lab results includes structured quantities, coded values, integers and booleans from observations categorized as laboratory on the loaded summary page. It excludes the four named measurements and standalone pressure components. Free-text results and component-only lab panels are omitted.

The export is a partial FHIR document, which may lack required IPS sections. It includes the displayed name and birth date when available. The app builds new document-local references and copies selected clinical fields only. Source narratives, notes, extensions, linked resources, doses and other clinical context are omitted. This is a demo, not a complete clinical record.

## Offline sharing test

Run `python tests/sharing.py /path/to/assets` with Python Playwright, cryptography, Pillow, zxing-cpp and Chromium at /usr/bin/chromium. Supply qrcode.min.js from qrcodejs 1.0.0 and a browser ESM bundle named jose.js built from jose 4.15.5. For example, in a temporary directory run

```sh
npm install jose@4.15.5 qrcodejs@1.0.0 esbuild
node_modules/.bin/esbuild node_modules/jose/dist/browser/index.js --bundle --format=esm --outfile=jose.js
cp node_modules/qrcodejs/qrcode.min.js .
```

The test uses synthetic SMART data and intercepts uploads locally. It decrypts each captured JWE with the generated link key and checks the resources, references, exclusion markers and QR display.
