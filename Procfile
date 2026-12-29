web: sh -c 'python seed_admin.py || true; exec gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 120'
