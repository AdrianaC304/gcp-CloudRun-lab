# Cloud Run Laboratory [![Google Cloud](https://img.shields.io/badge/-Google%20Cloud-4285F4?logo=googlecloud&logoColor=white&labelColor=174EA6)](https://cloud.google.com/run)

Hands-on lab for the **Cloud Run & Cloud Run Functions** session.
You will build a complete **ingest → transform → visualize** pipeline with the three flavours of Cloud Run. Along the way you will hit **5 challenges** 🧩: each one appears right at the step where you need it, and you must solve it before moving on.

- Professor: [Adriana Campos](https://github.com/AdrianaC304)

![Architecture](docs/architecture.png)

| # | Component | What it does |
|---|---|---|
| 1 | **Ingest** · Cloud Run function `on-upload` | When a CSV lands in `landing-bucket`, Eventarc triggers the function, which cleans the rows and loads them into `lab.orders_raw` (BigQuery). |
| 2 | **Transform** · Cloud Run job `daily-kpis` | Reads `orders_raw` and computes sales per day, country and product into `lab.daily_kpis`. Runs with **3 tasks in parallel**; each one processes its own countries using `CLOUD_RUN_TASK_INDEX`. |
| 3 | **Visualize** · Cloud Run service `sales-dashboard` | Streamlit dashboard that reads `daily_kpis`. The **Refresh** button executes the job. |
| 4 | **Cloud Scheduler** | Executes the job every night at 02:00. |
| 5 | **Artifact Registry** | Stores the images built by `gcloud run deploy --source`. |
| – | **Cloud Logging** | Logs from the function, from each job task and from the service. |

**Lab map**

| Step | You build | Challenge inside the step |
|---|---|---|
| 1 | Project setup | – |
| 2 | Function `on-upload` | 🧩 1 · Clean the data |
| 3 | Job `daily-kpis` | 🧩 2 · Compute the KPIs · 🧩 5a · Parallel tasks |
| 4 | Service `sales-dashboard` | 🧩 3 · A new chart · 🧩 4 · Canary release · 🧩 5b · Scale to zero |
| 5 | Cloud Scheduler | – |

---

## 0. Before you start

You will work from **Visual Studio Code** on your own computer: you edit the code there and run every command in its integrated terminal.

### 0.1 What you need

- A Google Cloud project **with billing enabled**. The lab fits comfortably within the free tier if you do the clean-up at the end (step 7).
- [**Visual Studio Code**](https://code.visualstudio.com/) with the **Python** extension (`ms-python.python`).
- [**Git**](https://git-scm.com/downloads).
- [**Python 3.12**](https://www.python.org/downloads/) (3.10 or newer works).
- [**Google Cloud CLI**](https://cloud.google.com/sdk/docs/install): it installs `gcloud` and `bq`.

> 🪟 **Windows:** the scripts are written in Bash. Use [WSL](https://learn.microsoft.com/windows/wsl/install) (recommended, with the VS Code **WSL** extension) or **Git Bash** as the terminal in VS Code. On macOS and Linux the default terminal works.

### 0.2 Open the project in VS Code

```bash
git clone https://github.com/<user>/gcp-cloud-run-lab.git
code gcp-cloud-run-lab/02_Laboratory
```

Or in VS Code: **File → Open Folder…** and choose the `02_Laboratory` folder inside `gcp-cloud-run-lab`.
Open the integrated terminal with **Terminal → New Terminal** (`` Ctrl+` ``). It starts in the `02_Laboratory` folder.

### 0.3 Log in to Google Cloud

```bash
gcloud auth login                        # opens the browser: log in with your Google account
gcloud config set project YOUR_PROJECT_ID
gcloud config list                       # check that account and project are correct
```

### 0.4 Create a Python virtual environment

You will use it to run the tests in Challenge 1.

```bash
python3 -m venv .venv
source .venv/bin/activate                # Windows (Git Bash): source .venv/Scripts/activate
```

When VS Code asks *"We noticed a new environment has been created…"*, click **Yes** so it uses `.venv`. You can also choose it with **Ctrl+Shift+P → Python: Select Interpreter**.

> Run **all** commands from the `02_Laboratory` folder in the VS Code terminal. Every time you open a new terminal, reload the variables with `source setup/00_env.sh` (and `source .venv/bin/activate`).

---

## 1. Prepare the project

```bash
bash setup/01_setup.sh
source setup/00_env.sh
```

This enables the APIs and creates the bucket, the `lab` dataset with its two tables, the Artifact Registry repository and **one service account per component** with only the permissions it needs (least privilege).

🔎 Open `setup/01_setup.sh` and find which roles each service account gets. You will need them for the final questions.

---

## 2. Ingest: the function

### 2.1 Deploy and upload the first file

```bash
bash deploy/01_function.sh
gcloud storage cp data/orders_week1.csv gs://$LANDING_BUCKET/
```

Wait ~30 seconds and check that the data has arrived:

```bash
bq query --nouse_legacy_sql 'SELECT COUNT(*) AS total_rows FROM lab.orders_raw'
gcloud functions logs read $FUNCTION_NAME --region=$REGION --limit=10
```

### 2.2 Look at the data quality

Run this query in the **BigQuery console**:

1. Open the [BigQuery console](https://console.cloud.google.com/bigquery) and check that your project is selected at the top.
2. In the **Explorer** panel, expand your project → dataset `lab` → table `orders_raw`. Have a look at the **Schema** and **Preview** tabs.
3. Click **＋** (*Untitled query*) to open a new query editor and paste:
   ```sql
   SELECT
     country,
     COUNT(*)                AS total_rows,
     MIN(quantity)           AS min_qty,
     COUNTIF(product = "")   AS empty_product
   FROM lab.orders_raw
   GROUP BY country
   ORDER BY country
   ```
4. Click **▶ Run** and look at the **Query results** at the bottom.

Notice anything odd? Look at the country codes, the minimum quantities and the empty products.

### 2.3 Upload the second week

```bash
gcloud storage cp data/orders_week2.csv gs://$LANDING_BUCKET/
```

Run the `COUNT(*)` query again. **No new rows arrive.** Find out why in the logs (`gcloud functions logs read $FUNCTION_NAME --region=$REGION` or in **Cloud Logging**).

### 🧩 Challenge 1 · Clean the data

The function trusts its input: dirty rows reach BigQuery, and a single bad number makes it fail for the whole file.

1. Complete the `TODO` in `clean_row()` in `function/on_upload/main.py`.

   `clean_row` is a Python **function**. `on_upload` calls it once for every row of the CSV:
   ```python
   def clean_row(row: dict) -> dict | None:
   ```
   - **Input** (`row: dict`): one CSV row as a dictionary. All values arrive as **text**, for example `{"country": " es", "quantity": "abc", ...}`.
   - **Output** (`-> dict | None`): the clean row with the right types, or `None` to **drop** that row.

   `on_upload` only loads into BigQuery the rows that are not `None`. So if `clean_row` returns `None` for a bad row, only that row is lost; if it raises an error (like `int("abc")`), the whole file is lost.
2. Test it locally before deploying:
   ```bash
   pip install -r function/on_upload/requirements.txt pytest
   python -m pytest tests/
   ```
3. Once all tests pass, redeploy, empty the table and upload both files again:
   ```bash
   bash deploy/01_function.sh
   bq query --nouse_legacy_sql 'TRUNCATE TABLE lab.orders_raw'
   gcloud storage cp data/orders_week1.csv data/orders_week2.csv gs://$LANDING_BUCKET/
   ```
4. Run the data-quality query from 2.2 again: the odd values should be gone.
5. In the logs, the function reports how many rows it dropped from each file. **How many are there?**

✅ **Checkpoint:** `pytest` is green, both files are loaded and `orders_raw` only has clean rows. Now the job will work on good data.

---

## 3. Transform: the job

### 3.1 Deploy and run

```bash
bash deploy/02_job.sh
gcloud run jobs execute $JOB_NAME --region=$REGION --wait
bq query --nouse_legacy_sql 'SELECT * FROM lab.daily_kpis ORDER BY computed_at DESC LIMIT 10'
```

In the console, go to **Cloud Run → Jobs → daily-kpis → Executions** and open the execution: you will see the **3 tasks**.

Do the `orders`, `units` and `revenue` numbers make sense? They are all zero: the query is not finished.

### 🧩 Challenge 2 · Compute the KPIs

1. Complete the `TODO` in `job/daily_kpis/kpis.sql`: replace the three `0` (`orders`, `units`, `revenue`) with the real calculations.

   💡 **Test it first in the BigQuery console.** The words starting with `@` are **parameters**: when the job runs, `main.py` fills them in (`@task_index` = 0, 1 or 2 · `@task_count` = 3 · `@execution` = execution name). In the console nobody fills them, so you must replace them by hand:
   - Copy **only the `SELECT ... GROUP BY` part**, without the `INSERT INTO` line (otherwise you would write test rows into `daily_kpis`).
   - Replace `@execution` with `'test'`, `@task_count` with `1` and `@task_index` with `0`. With `MOD(..., 1) = 0` the filter is always true, so you see **all** countries, as if a single task did all the work.
   - When the results make sense, copy only your three calculations back into `kpis.sql` and **leave the `@` parameters as they are**.
2. Deploy and run:
   ```bash
   bash deploy/02_job.sh
   gcloud run jobs execute $JOB_NAME --region=$REGION --wait
   ```
3. Check the results with the `bq query` from 3.1: the numbers are no longer zero.
4. In **Cloud Logging**, look for the lines `Task X/3: N KPI rows written`. **Which task processed the most rows? Why aren't they equal?**

### 🧩 Challenge 5a · Observe the parallel tasks

1. Change the job to 4 tasks (`--tasks=4 --parallelism=4` in `deploy/02_job.sh`), deploy and run it again.
2. There are 5 countries: **how are they distributed? Does any task end up with no work?**
3. Put it back to `--tasks=3 --parallelism=3` and redeploy before going on.

✅ **Checkpoint:** `daily_kpis` has real numbers from the latest execution. The dashboard will read them.

---

## 4. Visualize: the dashboard

### 4.1 Deploy the first version (v1)

```bash
bash deploy/03_dashboard.sh
```

Open the URL printed at the end. You will see the headline numbers and **2 charts**. Try the **↻ Refresh** button: it starts a new execution of the job. Check it in the Cloud Run console.

### 🧩 Challenge 3 · A new chart

Complete the `TODO` in `service/sales_dashboard/app.py`: add the **Top 5 products by revenue** chart.

⚠️ **Don't** run `deploy/03_dashboard.sh` again: v1 must stay in production for the next challenge.

### 🧩 Challenge 4 · Canary release

Release your version with the new chart **without affecting users**:

```bash
bash deploy/05_dashboard_canary.sh
```

1. Open the `canary---...` URL and check that the new chart appears (the version shows as `app v2`). The normal URL still shows v1.
2. Answer `y` to send 10% of the traffic to the new version, and check the split in **Cloud Run → sales-dashboard → Revisions**.
3. Move to 100% (`--to-latest`). Then **roll back** to the previous revision. **Did you have to rebuild the image?**
4. Promote v2 to 100% again so the dashboard ends with the 3 charts.

### 🧩 Challenge 5b · Scale to zero

Leave the dashboard unopened for 15 minutes (you can do step 5 meanwhile). Then, in **Cloud Run → sales-dashboard → Metrics**, look at *Instance count*. **What happened?**

✅ **Checkpoint:** the dashboard shows 3 charts at 100% of the traffic.

---

## 5. Scheduler

```bash
bash deploy/04_scheduler.sh
gcloud scheduler jobs run $SCHEDULER_NAME --location=$REGION   # run it now instead of waiting until 02:00
```

Check in **Cloud Run → Jobs → daily-kpis → Executions** that a new execution has started, and reload the dashboard.

---

## 6. Questions to think about

1. Why is the KPI calculation a **job** and not a **service**? And why is ingestion a **function**?
2. Each component has its own service account. What could happen if all three used the same one with the `Editor` role?
3. The dashboard reads `daily_kpis` and not `orders_raw`. What is the advantage, in cost and in speed?
4. The dashboard was deployed as public (`--no-invoker-iam-check`: anyone with the URL can open it). What is the risk in a real company? How would you protect it?
5. If you upload the same CSV twice, what happens to the data? How would you prevent it?

---

## 7. Clean-up (don't skip it!)

```bash
bash setup/99_cleanup.sh
```
