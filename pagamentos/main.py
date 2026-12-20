import os
import requests
from flask import Flask, render_template, request
from pymongo import MongoClient

app = Flask(__name__)
uri = os.getenv("MONGO_URI", "mongodb://mongo:27017/")
cliente = MongoClient(uri, serverSelectionTimeoutMS=3000)
colecao = cliente["FootStyle"]["pagamentos"]

ENCOMENDAS_URL = os.getenv("ENCOMENDAS_URL", "http://api-encomendas:5000")


@app.post("/pagamentos")
def pagar():
    # Corpo: {"encomenda_id": "..."}
    encomenda_id = request.get_json()["encomenda_id"]

    # 1. Pedir a encomenda ao serviço Encomendas
    resposta = requests.get(f"{ENCOMENDAS_URL}/encomendas/{encomenda_id}")
    if resposta.status_code != 200:
        return {"erro": "Encomenda não encontrada"}, 404
    encomenda = resposta.json()
    if encomenda["estado"] != "pendente":
        return {"erro": "A encomenda já não está pendente"}, 409

    # 2. Pagamento simulado: é sempre aprovado
    colecao.insert_one({"encomenda_id": encomenda_id, "valor": encomenda["total"],
                        "estado": "aprovado"})

    # 3. Avisar o serviço Encomendas que foi pago
    confirmacao = requests.post(f"{ENCOMENDAS_URL}/encomendas/{encomenda_id}/confirmar")
    if confirmacao.status_code != 200:
        return confirmacao.json(), confirmacao.status_code
    return {"mensagem": "Pagamento aprovado", "valor": encomenda["total"]}


@app.get("/")
def pagina_inicial():
    return render_template("index.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0")
