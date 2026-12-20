import os
import requests
from bson import ObjectId
from flask import Flask, render_template, request
from pymongo import MongoClient

app = Flask(__name__)
uri = os.getenv("MONGO_URI", "mongodb://mongo:27017/")
cliente = MongoClient(uri, serverSelectionTimeoutMS=3000)
colecao = cliente["FootStyle"]["encomendas"]

# Dentro do Docker usamos o nome do serviço e a porta interna (Aula 7/8)
PRODUTOS_URL = os.getenv("PRODUTOS_URL", "http://api-produtos:5000")
UTILIZADORES_URL = os.getenv("UTILIZADORES_URL", "http://api-utilizadores:5000")


def obter_utilizador():
    """Pergunta ao serviço Utilizadores quem é o dono do token."""
    resposta = requests.get(UTILIZADORES_URL + "/validar",
                            headers={"Authorization": request.headers.get("Authorization", "")})
    if resposta.status_code != 200:
        return None
    return resposta.json()


@app.get("/")
def pagina_inicial():
    # A lista de produtos vem do serviço Produtos (Aula 7)
    produtos = requests.get(PRODUTOS_URL + "/produtos").json()
    return render_template("index.html", produtos=produtos)


@app.post("/encomendas")
def criar_encomenda():
    # Corpo: {"produto_id": 1, "tamanho": "42", "quantidade": 1}
    utilizador = obter_utilizador()
    if utilizador is None:
        return {"erro": "Faça login primeiro"}, 401

    dados = request.get_json()
    produto_id = dados["produto_id"]
    tamanho = dados["tamanho"]
    quantidade = dados.get("quantidade", 1)

    # Verificar o stock no serviço Produtos
    resposta = requests.get(f"{PRODUTOS_URL}/produtos/{produto_id}/disponibilidade",
                            params={"tamanho": tamanho})
    if resposta.status_code != 200:
        return {"erro": "Produto não encontrado"}, 404
    produto = resposta.json()
    if produto["quantidade"] < quantidade:
        return {"erro": "Stock insuficiente para esse tamanho"}, 409

    encomenda = {
        "email": utilizador["email"],
        "produto_id": produto_id,
        "tamanho": tamanho,
        "quantidade": quantidade,
        "total": round(produto["preco"] * quantidade, 2),
        "estado": "pendente",
    }
    resultado = colecao.insert_one(encomenda)
    return {"id": str(resultado.inserted_id), "total": encomenda["total"],
            "estado": "pendente"}, 201


@app.get("/encomendas")
def listar_encomendas():
    utilizador = obter_utilizador()
    if utilizador is None:
        return {"erro": "Faça login primeiro"}, 401
    encomendas = []
    for e in colecao.find({"email": utilizador["email"]}):
        e["id"] = str(e.pop("_id"))
        encomendas.append(e)
    return encomendas


@app.get("/encomendas/<id>")
def ver_encomenda(id):
    # Usado também pelo serviço Pagamentos (sem token) para saber o total a cobrar
    encomenda = colecao.find_one({"_id": ObjectId(id)})
    if encomenda is None:
        return {"erro": "Encomenda não encontrada"}, 404
    encomenda["id"] = str(encomenda.pop("_id"))
    return encomenda


@app.post("/encomendas/<id>/confirmar")
def confirmar_pagamento(id):
    # Chamado pelo serviço Pagamentos quando o pagamento é aceite
    encomenda = colecao.find_one({"_id": ObjectId(id)})
    if encomenda is None:
        return {"erro": "Encomenda não encontrada"}, 404
    if encomenda["estado"] == "paga":
        return {"mensagem": "Encomenda já estava paga"}

    # Abater o stock no serviço Produtos
    resposta = requests.post(f"{PRODUTOS_URL}/produtos/{encomenda['produto_id']}/abater",
                             json={"tamanho": encomenda["tamanho"],
                                   "quantidade": encomenda["quantidade"]})
    if resposta.status_code != 200:
        colecao.update_one({"_id": encomenda["_id"]}, {"$set": {"estado": "cancelada"}})
        return {"erro": "Stock já não disponível, encomenda cancelada"}, 409

    colecao.update_one({"_id": encomenda["_id"]}, {"$set": {"estado": "paga"}})
    return {"mensagem": "Encomenda paga"}


if __name__ == "__main__":
    app.run(host="0.0.0.0")
