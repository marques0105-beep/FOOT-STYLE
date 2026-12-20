import os
from flask import Flask, render_template, request
from pymongo import MongoClient

app = Flask(__name__)
uri = os.getenv("MONGO_URI", "mongodb://mongo:27017/")
cliente = MongoClient(uri, serverSelectionTimeoutMS=3000)
colecao = cliente["FootStyle"]["produtos"]

# Dados iniciais (só se a coleção estiver vazia).
# "tamanhos" guarda o stock: {"42": 5} = 5 pares do tamanho 42.
if colecao.count_documents({}) == 0:
    colecao.insert_many([
        {"_id": 1, "nome": "Nike Air Zoom Pegasus", "preco": 129.99,
         "tamanhos": {"40": 6, "41": 3, "42": 5, "43": 2}},
        {"_id": 2, "nome": "Adidas Ultraboost", "preco": 149.90,
         "tamanhos": {"40": 5, "42": 8, "43": 4}},
        {"_id": 3, "nome": "New Balance 574", "preco": 99.00,
         "tamanhos": {"41": 7, "42": 0, "43": 6}},
    ])


def obter_produtos():
    produtos = []
    for p in colecao.find():
        p["id"] = p.pop("_id")
        produtos.append(p)
    return produtos


@app.get("/produtos")
def listar_produtos():
    return obter_produtos()


@app.get("/produtos/<int:produto_id>/disponibilidade")
def disponibilidade(produto_id):
    # Exemplo: /produtos/1/disponibilidade?tamanho=42
    tamanho = request.args.get("tamanho", "")
    produto = colecao.find_one({"_id": produto_id})
    if produto is None:
        return {"erro": "Produto não encontrado"}, 404
    quantidade = produto["tamanhos"].get(tamanho, 0)
    return {"quantidade": quantidade, "disponivel": quantidade > 0, "preco": produto["preco"]}


@app.post("/produtos/<int:produto_id>/abater")
def abater_stock(produto_id):
    # Corpo: {"tamanho": "42", "quantidade": 1}
    dados = request.get_json()
    tamanho = dados["tamanho"]
    quantidade = dados["quantidade"]
    # O filtro e o $inc ficam na mesma operação: só abate se houver stock suficiente.
    produto = colecao.find_one_and_update(
        {"_id": produto_id, "tamanhos." + tamanho: {"$gte": quantidade}},
        {"$inc": {"tamanhos." + tamanho: -quantidade}},
    )
    if produto is None:
        return {"erro": "Stock insuficiente"}, 409
    return {"mensagem": "Stock atualizado"}


@app.get("/")
def pagina_inicial():
    return render_template("index.html", produtos=obter_produtos())


if __name__ == "__main__":
    app.run(host="0.0.0.0")
