import os


def run(data_dir, token, port):
    os.environ['COPITO_DATA_DIR'] = data_dir
    os.environ['COPITO_TOKEN'] = token
    from .app import app
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=int(port), log_level='warning', access_log=False)
