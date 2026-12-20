# CareerAI Resume Builder Upgrade

## Included changes

- Added optional Date of Birth, Gender and Marital Status fields to Personal Details.
- Added a separate Include checkbox for each personal-detail field. Date of Birth, Gender and Marital Status are hidden from the resume by default; existing fields retain their previous default visibility.
- Changed the profile-photo editor thumbnail and live resume preview to a circular, center-cropped photo. The PDF renderer now embeds a transparent circular crop for templates that include profile photos. The ATS template continues to omit photos by design.
- Fixed certificate visibility when a user uploads a file without typing a certificate name. The file name is used as a display-name fallback, the live preview refreshes after upload/removal, and the PDF lists the uploaded document name.
- PDF generation now resolves certificate file metadata only for files owned by the signed-in student. Saved-resume PDF downloads also enrich certificate metadata before rendering.
- Added regression tests for certificate-only entries, personal-field visibility and circular PDF photo masking.

## Certificate document behavior

The resume PDF lists the certificate title and available metadata (issuer, completion date, ID, verification URL and uploaded document name). The original certificate file remains in private storage for the signed-in user to preview or download; it is not inserted as a full scanned certificate page into the resume PDF.

## Important

This source ZIP deliberately excludes `.env`, local database files, uploaded documents, virtual environments and Python cache files. Keep those private files from the existing project folder; do not replace them with copies from this ZIP.
