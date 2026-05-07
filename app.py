import os
from dotenv import load_dotenv
from flask import Flask, request, render_template
from database import inicializar_banco
from weather_service import buscar_clima_por_cidade

# Força a leitura do .env na pasta atual
pasta_atual = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(pasta_atual, '.env'))

app = Flask(__name__)


inicializar_banco()

@app.route('/', methods=["GET"])
def home():
    cidade = request.args.get('cidade', '').strip()
    weather = None
    error = None

    if cidade:
        result = buscar_clima_por_cidade(cidade)
        if result['error']:
            error = result['message']
        else:
            weather = result['data']

    return render_template(
        template_name_or_list='index.html',
        weather=weather,
        error=error,
        cidade=cidade
    )

if __name__ == '__main__':
    app.run(debug=True)