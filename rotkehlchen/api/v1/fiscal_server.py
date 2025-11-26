"""
Servidor Flask minimalista para endpoints fiscais.
Usado pelo Rotki Office Edition frontend.
"""
from flask import Flask
from flask_cors import CORS
from rotkehlchen.api.v1.fiscal_api import fiscal_bp
from rotkehlchen.api.v1.auth import auth_blueprint

def create_app():
    """Cria e configura a aplicação Flask."""
    app = Flask(__name__)
    
    # Configurar CORS
    CORS(app, resources={
        r"/api/*": {
            "origins": "*",
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"],
        }
    })
    
    # Registrar blueprints
    app.register_blueprint(fiscal_bp)
    app.register_blueprint(auth_blueprint)
    
    return app


if __name__ == '__main__':
    app = create_app()
    print('[Fiscal API] Starting server on http://localhost:4244')
    app.run(host='0.0.0.0', port=4244, debug=False)
