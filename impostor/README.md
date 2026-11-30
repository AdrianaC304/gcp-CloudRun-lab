# 🕵️ Impostor stores

Every student deploys an online store on **Cloud Run** and registers its URL in a **central directory** run by the teacher. All stores should sell exactly the **official catalog**… but some of them are **impostors**: they change prices and sell products that don't exist. Your mission: find them.

| Role | Component | What it is |
|---|---|---|
| Teacher | `store-directory` | **Cloud Run function** with HTTP trigger. Stores the list in **Firestore**. |
| Student | `store-<name>` | **Cloud Run service** (Flask). Reads the catalog from the directory. |

### The directory API

| Request | What it does |
|---|---|
| `GET /` | List of registered stores (a web page in the browser, JSON with `curl`) |
| `POST /` | Register a store: `{"student": "ana", "url": "https://..."}` |
| `GET /catalog` | The official catalog |
| `GET /audit` | **Teacher only** (header `X-Teacher-Token`): checks every store and says which ones are impostors |

The list is saved in **Firestore**, not in memory: function instances shut down when there is no traffic and everything in memory would be lost.

### The store

| Request | What it does |
|---|---|
| `GET /` | The shop |
| `GET /api/products` | The products in JSON |

---

## Projects

| Role | Project |
|---|---|
| 👩‍🏫 Teacher (directory) | `serverless-477916` |
| 🧑‍🎓 Student (stores) | `turing-runway-456309-b1` |

They are set in `impostor/env.sh`. Each student uses their own project: `STUDENT_PROJECT=<their-project> bash impostor/deploy_store.sh ...`

## 👩‍🏫 Teacher

```bash
bash impostor/setup.sh              # APIs, Firestore, service accounts
bash impostor/deploy_directory.sh   # prints the directory URL and the audit command
```

Share the **directory URL** with the students and tell some of them, in private, to deploy their store as an **impostor**.

At the end, reveal the impostors with the audit command printed by `deploy_directory.sh` (the token is saved in `impostor/.teacher_token`).

## 🧑‍🎓 Student

1. Deploy your store in the student project:
   ```bash
   bash impostor/deploy_store.sh <your-name>
   ```
   If the teacher told you that you are an impostor:
   ```bash
   bash impostor/deploy_store.sh <your-name> impostor
   ```
   The script reads the directory URL from the teacher project. If you don't have access to it, pass the URL the teacher gave you: `DIRECTORY_URL=https://... bash impostor/deploy_store.sh <your-name>`
2. Register it in the directory with the `curl -X POST ...` command printed at the end.
3. Open the directory URL in the browser and visit the other stores.
4. Compare each store with the official catalog (`<directory-url>/catalog`). **Who are the impostors?**
   Tip: `/api/products` gives you the products in JSON, easier to compare than the web page.

---

## 🎭 Playing both roles

You can be the teacher and several students at the same time:

```bash
bash impostor/setup.sh                              # teacher project
bash impostor/deploy_directory.sh                   # teacher project

bash impostor/deploy_store.sh adriana               # student project: honest store
bash impostor/deploy_store.sh lucia impostor        # student project: impostor store
```

Register both stores with the `curl` commands that the script prints, try to find the impostor yourself, and then check with the audit.

## Clean-up

```bash
bash impostor/cleanup.sh
```

---

## Questions to think about

1. Anyone can `POST` to the directory, even with **another student's name**. What could an impostor do with that? How would you protect it?
2. Why is the directory a **function** and the store a **service**?
3. What would happen if the directory kept the list in a Python variable instead of Firestore?
4. The store reads the catalog from the directory. What happens to all the stores if the directory goes down?
