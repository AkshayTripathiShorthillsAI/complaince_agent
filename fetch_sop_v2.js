const fs = require("fs");
const { google } = require("googleapis");

async function main() {
  try {
    // 1. Load Tokens
    const tokenPath = "/config/.gdrive-server-credentials.json";
    if (!fs.existsSync(tokenPath)) throw new Error(`Missing ${tokenPath}`);
    const tokens = JSON.parse(fs.readFileSync(tokenPath));

    // 2. Load Client Keys
    const keyPath = "/config/gcp-oauth.keys.json";
    if (!fs.existsSync(keyPath)) throw new Error(`Missing ${keyPath}`);
    const keys = JSON.parse(fs.readFileSync(keyPath));
    const { client_id, client_secret, redirect_uris } =
      keys.installed || keys.web;

    // 3. Authenticate
    const auth = new google.auth.OAuth2(
      client_id,
      client_secret,
      redirect_uris[0]
    );
    auth.setCredentials(tokens);

    const drive = google.drive({ version: "v3", auth });

    // 4. Search for SOP-QC-008
    const q = "name contains 'SOP-QC-008' and trashed=false";
    const res = await drive.files.list({
      q,
      fields: "files(id, name, mimeType)",
      pageSize: 10
    });
    
    if (!res.data.files.length) {
      throw new Error("SOP-QC-008 not found in Drive");
    }

    const file = res.data.files[0];
    console.error(`Found: ${file.name} (${file.mimeType})`);

    // 5. Download based on MIME type
    let content;
    if (file.mimeType.includes("google-apps")) {
      // Export Google Docs as plain text
      const exp = await drive.files.export(
        { fileId: file.id, mimeType: "text/plain" },
        { responseType: "text" }
      );
      content = exp.data;
    } else if (file.mimeType === "application/pdf") {
      // For PDF, we need binary handling - download and save
      const dest = fs.createWriteStream("/tmp/sop.pdf");
      const exp = await drive.files.get(
        { fileId: file.id, alt: "media" },
        { responseType: "stream" }
      );
      await new Promise((resolve, reject) => {
        exp.data
          .pipe(dest)
          .on("finish", resolve)
          .on("error", reject);
      });
      console.log("PDF downloaded to /tmp/sop.pdf");
      return;
    } else {
      // Plain text or other formats
      const get = await drive.files.get(
        { fileId: file.id, alt: "media" },
        { responseType: "text" }
      );
      content = get.data;
    }

    console.log(content);
  } catch (e) {
    console.error("ERROR:", e.message);
    process.exit(1);
  }
}
main();
