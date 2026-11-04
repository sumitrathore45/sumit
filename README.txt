FPS ACCSOFT - College Management System

RUN
1. Extract ZIP.
2. Open the FPS_ACCSOFT folder in VS Code.
3. Open Terminal in the folder containing app.py.
4. Run: python -m pip install -r requirements.txt
5. Run: python app.py
6. Open: http://127.0.0.1:5000

ADMIN LOGIN
Username/mobile: 9753285462
Password: @sumit321
Only one admin account is created automatically.

STUDENT LOGIN
Admin creates a student in Admin > Students.
Username = Roll number; initial password = Roll number.
Student must change password on first login.
Student can view only their own attendance and fees, upload own photo, and change own password.

FACULTY LOGIN
Admin creates Faculty ID and temporary password under Faculty.
Faculty must change password on first login.
Admin creates class and assigns faculty under Classes.
Faculty can mark attendance only for classes assigned to them.

IMPORTANT
This is a local/demo academic project. Before public deployment, set a strong FPS_SECRET_KEY environment variable, disable Flask debug mode, use HTTPS, add CSRF protection, upload size limits, and production security review. Keep the database backup safe. Existing demo database files should be backed up before replacing project versions.
