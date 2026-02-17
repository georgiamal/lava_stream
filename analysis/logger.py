import os
import csv
from datetime import datetime


def log(settings, performance):

    file_name="log.csv"
    file_exists = os.path.exists(file_name)

    # using 'a' for append, creates file if it doesn't exist
    with open(file_name, mode="a", newline="") as f:
        headers = [
            "Datetime", "Video used", "Width", "Height", "Winsize", "Searchsize", "Overlap", "Dt", "Mask threshold", 
            "Max iterations", "Kernel size", "Step", "Time per frame (sec)"
        ]

        writer = csv.DictWriter(f, headers)

        # if its the first time then write the headers first
        if not file_exists:
            print("here")
            writer.writeheader()

        if performance["frames"] > 0:
            time_per_frame = (performance["run_time"] / performance["frames"])
        else:
            time_per_frame = 0

        writer.writerow({
            "Datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "Video used": settings.get("video", "-"),
            "Width": settings.get("desired_width", "-"),
            "Height": settings.get("desired_height", "-"),
            "Winsize": settings.get("winsize", "-"),
            "Searchsize": settings.get("searchsize", "-"),
            "Overlap": settings.get("overlap", "-"),
            "Dt": settings.get("dt", "-"),
            "Mask threshold": settings.get("threshold", "-"),
            "Max iterations": settings.get("max_iter", "-"),
            "Kernel size": settings.get("kernel_size", "-"),
            "Step": settings.get("step", "-"),
            "Time per frame (sec)": round(time_per_frame, 2)
        })

