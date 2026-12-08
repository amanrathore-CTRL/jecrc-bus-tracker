from gevent import monkey

monkey.patch_all()

import os
from app import create_app
from app.extensions import db, socketio
from app.seed import seed_demo_data

app = create_app(os.environ.get("FLASK_ENV", "development"))

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        if app.config.get("AUTO_SEED_DEMO"):
            seed_demo_data()
    port = int(os.environ.get("PORT", "5000"))
    print(f"Starting JECRC Bus Tracker API on http://0.0.0.0:{port} (async_mode={socketio.async_mode})")
    socketio.run(app, host="0.0.0.0", port=port, debug=False)
