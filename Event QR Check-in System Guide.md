# Event QR Check-in System:

Nov 21, 2026 · @JM



## Project overview

We are building a system where attendees register on a web form, receive a unique QR ticket by email, and get checked in by scanning that QR code on event day. Step 1 is already built and tested.

1. **Step 1: Registration form and database (done).** A web form saves each attendee's name, email, organization and contact number, and gives them a unique ticket ID.
2. **Step 2: QR code generation.** Turn each ticket ID into a QR code image.
3. **Step 3: Email delivery.** Automatically email the QR code to the attendee after they register.
4. **Step 4: Check-in scanner.** Scan the QR code on event day and mark the attendee as Checked In.

The one idea that connects everything is the **ticket ID**. It is created in Step 1, encoded into the QR code in Step 2, emailed in Step 3, and looked up in Step 4. The QR code contains only this ID, nothing else.

## 

## Getting started



1. Install Python 3 and check it works by running `python --version` in a terminal. On Windows, `py --version` also works.
2. Put the five Step 1 files together in one folder, for example `event-checkin`.
3. Open a terminal in that folder and run:



```
pip install -r requirements.txt
python app.py


```

4. Open `http://127.0.0.1:5000` in a browser and submit a test registration. You should see a ticket ID.
5. Open `http://127.0.0.1:5000/api/attendees` to see the saved entry.



If pip prints a warning that `flask.exe` is not on PATH, ignore it. The project is started with `python app.py`, so that warning does not matter.



|File|What it does|
|-|-|
|`index.html`|The registration form the attendee sees|
|`style.css`|The form's look (simple card layout)|
|`script.js`|Checks the fields, then sends them to the server|
|`app.py`|The backend: saves entries to the database and creates the ticket ID|
|`requirements.txt`|The Python packages to install|
|`attendees.db`|The database file, created automatically the first time you run the app|



To reset your test data, stop the server (Ctrl+C) and delete `attendees.db`.

