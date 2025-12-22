const fs = require("fs");
const { google } = require("googleapis");

async function main() {
  try {
    // 1. Load Tokens (Access/Refresh)
    const tokenPath = "/config/.gdrive-server-credentials.json";
    if (!fs.existsSync(tokenPath)) throw new Error(`Missing ${tokenPath}`);
    const tokens = JSON.parse(fs.readFileSync(tokenPath));

    // 2. Load Client Keys (ID/Secret)
    const keyPath = "/config/gcp-oauth.keys.json";
    if (!fs.existsSync(keyPath)) throw new Error(`Missing ${keyPath}`);
    const keys = JSON.parse(fs.readFileSync(keyPath));
    const { client_id, client_secret, redirect_uris } =
      keys.installed || keys.web;

    // 3. Authenticate with Refresh Capability
    const auth = new google.auth.OAuth2(
      client_id,
      client_secret,
      redirect_uris[0]
    );
    auth.setCredentials(tokens);

    const drive = google.drive({ version: "v3", auth });

    // 3. Search & Download Loop
    const targetSOPs = ["SOP-QC-008"];

    for (const sopId of targetSOPs) {
      console.log(`Processing ${sopId}...`);
      const q = `name contains '${sopId}' and trashed=false`;

      const res = await drive.files.list({
        q,
        fields: "files(id, name, mimeType)",
      });

      if (!res.data.files.length) {
        console.warn(`Warning: ${sopId} not found.`);
        continue;
      }

      const file = res.data.files[0];

      // 4. Download
      if (file.mimeType.includes("google-apps")) {
        const exp = await drive.files.export({
          fileId: file.id,
          mimeType: "text/plain",
        });
        console.log(`[CONTENT]: ${exp.data}`);
      } else {
        // Assume PDF/Binary - Save to mounted volume
        const destPath = `/data/${file.name}`;
        const dest = fs.createWriteStream(destPath);
        const res = await drive.files.get(
          { fileId: file.id, alt: "media" },
          { responseType: "stream" }
        );
        await new Promise((resolve, reject) => {
          res.data
            .on("end", () => {
              console.log(`[FILE_SAVED]: ${destPath}`);
              resolve();
            })
            .on("error", reject)
            .pipe(dest);
        });
      }
    }
  } catch (e) {
    console.error(e);
    process.exit(1);
  }
}
main();
