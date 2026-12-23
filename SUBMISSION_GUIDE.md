# SWYNEX submission guide — Task 4

## 1. Verify locally
Extract the ZIP and open the inner project folder. Run `python server.py` and visit
http://127.0.0.1:8000/. Use the README demo. Run `python tests/validate.py --browser`
after installing QA dependencies, and inspect the resulting files under evidence/.
Keep browser evidence marked NOT RUN if your browser suite cannot run. Do not
submit false PASS claims. Take actual mobile and keyboard/failure screenshots
after observing the working output if the browser suite succeeds.

## 2. GitHub
Create a new repository named **SWYNEX-Test-and-Deploy** on your GitHub account.
Use an empty repository (do not initialize README). In VS Code, open the
folder that contains server.py and run these PowerShell commands:

```powershell
git init
git add .
git commit -m "Test and deploy HomeEase simulated service booking"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/SWYNEX-Test-and-Deploy.git
git push -u origin main
```

Replace YOUR-USERNAME with your account username. If a remote already exists,
run `git remote set-url origin https://github.com/YOUR-USERNAME/SWYNEX-Test-and-Deploy.git`.
Verify that your project files, evidence and README are visible, and that the
reviewer can access them. Upload only materials permitted by the internship.

The project link is your real GitHub repository URL after pushing, not the local
preview URL. GitHub Pages cannot run this Python backend.

## 3. LinkedIn explanation
After you personally perform and verify the browser checks, adapt this draft
accurately:

I worked on Task 4 — Test and Deploy of the SWYNEX simulated Service Booking Website.
I extended the previous mock API project with reproducible QA checks, improved
responsive navigation and keyboard focus handling, and tested normal inputs,
invalid requests, duplicate bookings, cancellation and failed-request recovery.

The project uses HTML, CSS, JavaScript and Python, with 24 supplied fictional
service records. The local sandbox preview and QA evidence are documented in
the repository, including any browser checks still pending.

Project: [paste your actual GitHub repository URL]

#WebDevelopment #SoftwareTesting #Python #JavaScript #Internship

Publish the post, open it, copy its link, and paste it in the project explanation
field. If you have no LinkedIn account, use a permission-appropriate Google Drive
explanation as allowed by the submission portal.

## 4. Checklist
- Working preview runs from the local Python server.
- Original inputs and generated data are identifiable.
- QA CSV includes expected vs observed results and actual evidence.
- Complete real-browser mobile, keyboard and failure verification before
  marking those specific checks as passed.
- README and DECISIONS record assumptions, steps, limitations and AI assistance.
- No secret keys or real customer information.
- Confirm repository and post links are accessible before submitting.
