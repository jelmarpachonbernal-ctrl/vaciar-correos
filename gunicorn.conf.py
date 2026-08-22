import os

bind = f"0.0.0.0:{os.environ.get('PORT', 8080)}"
workers = 1
threads = 4
worker_class = "gthread"
timeout = 120
accesslog = "-"

# Never preload the app in the master process: any future module-level
# work (config loading, lazy client setup) must happen per worker after
# fork, so the master can bind the port and start answering health
# probes immediately.
preload_app = False
