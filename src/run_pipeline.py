
import logging
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path


# =====================================================
# 1. PROJECT CONFIGURATION
# =====================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SOURCE_FOLDER = PROJECT_ROOT / "src"
LOG_FOLDER = PROJECT_ROOT / "logs"

LOG_FOLDER.mkdir(parents=True, exist_ok=True)

PYTHON_EXECUTABLE = sys.executable


# Pipeline execution order
PIPELINE_STEPS = [
    {
        "name": "Anomaly Detection",
        "script": SOURCE_FOLDER / "anomaly_detection.py",
        "timeout": 3600
    },
    {
        "name": "PostgreSQL Anomaly Loading",
        "script": SOURCE_FOLDER / "load_anomalies_to_postgres.py",
        "timeout": 3600
    },
    {
        "name": "Gemini AI Explanations",
        "script": SOURCE_FOLDER / "llm_anomaly_explainer.py",
        "timeout": 7200
    },
    {
        "name": "Email Alerts",
        "script": SOURCE_FOLDER / "email_alerts.py",
        "timeout": 1800
    }
]


# =====================================================
# 2. LOGGING CONFIGURATION
# =====================================================

timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

LOG_FILE = LOG_FOLDER / f"pipeline_{timestamp}.log"

logger = logging.getLogger("AI_Ecommerce_Pipeline")
logger.setLevel(logging.INFO)

logger.handlers.clear()

formatter = logging.Formatter(
    "%(asctime)s | %(levelname)s | %(message)s"
)

file_handler = logging.FileHandler(
    LOG_FILE,
    encoding="utf-8"
)

file_handler.setFormatter(formatter)

console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(formatter)

logger.addHandler(file_handler)
logger.addHandler(console_handler)


# =====================================================
# 3. EXECUTE ONE PIPELINE STEP
# =====================================================

def execute_step(step):

    step_name = step["name"]
    script_path = step["script"]
    timeout = step["timeout"]

    logger.info("=" * 60)
    logger.info("STARTING: %s", step_name)
    logger.info("Script path: %s", script_path)

    if not script_path.exists():
        raise FileNotFoundError(
            f"Script not found: {script_path}"
        )

    start_time = time.perf_counter()

    try:

        result = subprocess.run(
            [
                PYTHON_EXECUTABLE,
                str(script_path)
            ],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False
        )

        # Record standard output
        if result.stdout:
            for line in result.stdout.splitlines():
                logger.info("[OUTPUT] %s", line)

        # Record standard error
        if result.stderr:
            for line in result.stderr.splitlines():
                logger.warning("[STDERR] %s", line)

        duration = time.perf_counter() - start_time

        # Check process exit code
        if result.returncode != 0:

            logger.error(
                "%s FAILED. Exit code: %s",
                step_name,
                result.returncode
            )

            raise RuntimeError(
                f"{step_name} failed with exit code "
                f"{result.returncode}"
            )

        logger.info(
            "%s COMPLETED SUCCESSFULLY. Duration: %.2f seconds",
            step_name,
            duration
        )

        return duration

    except subprocess.TimeoutExpired:

        logger.exception(
            "%s exceeded its timeout of %s seconds",
            step_name,
            timeout
        )

        raise

    except Exception:

        logger.exception(
            "Error while executing %s",
            step_name
        )

        raise


# =====================================================
# 4. MAIN PIPELINE CONTROLLER
# =====================================================

def main():

    pipeline_start = time.perf_counter()

    completed_steps = []

    logger.info("=" * 60)
    logger.info("AI E-COMMERCE ANOMALY MONITORING PIPELINE")
    logger.info("Started at: %s", datetime.now())
    logger.info("Project root: %s", PROJECT_ROOT)
    logger.info("Python executable: %s", PYTHON_EXECUTABLE)
    logger.info("=" * 60)

    try:

        # Verify Python environment
        if not Path(PYTHON_EXECUTABLE).exists():
            raise FileNotFoundError(
                "Python executable was not found."
            )

        # Execute all pipeline steps sequentially
        for step in PIPELINE_STEPS:

            duration = execute_step(step)

            completed_steps.append({
                "name": step["name"],
                "duration": duration
            })

        total_duration = time.perf_counter() - pipeline_start

        logger.info("=" * 60)
        logger.info("PIPELINE COMPLETED SUCCESSFULLY")
        logger.info(
            "Completed steps: %s/%s",
            len(completed_steps),
            len(PIPELINE_STEPS)
        )
        logger.info(
            "Total execution time: %.2f seconds",
            total_duration
        )
        logger.info("Finished at: %s", datetime.now())
        logger.info("=" * 60)

        return 0

    except Exception:

        total_duration = time.perf_counter() - pipeline_start

        logger.exception("PIPELINE FAILED")

        logger.error(
            "Completed steps before failure: %s/%s",
            len(completed_steps),
            len(PIPELINE_STEPS)
        )

        logger.error(
            "Execution time before failure: %.2f seconds",
            total_duration
        )

        logger.error(
            "Remaining pipeline steps were not executed."
        )

        return 1

    finally:

        for handler in logger.handlers:
            handler.flush()


# =====================================================
# 5. ENTRY POINT
# =====================================================

if __name__ == "__main__":
    sys.exit(main())
