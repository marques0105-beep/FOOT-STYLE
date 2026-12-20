import os
import datetime
import jwt
from flask import Flask, render_template, request
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
uri = os.getenv("MONGO_URI", "mongodb://mongo:27017/")
SEGREDO = os.getenv("JWT_SECRET", "segredo-de-desenvolvimento-foot-style-2026")
cliente = MongoClient(uri, serverSelectionTimeoutMS=3000)
colecao = cliente["FootStyle"]["utilizadores"]


@app.post("/registar")
def registar():
    # Corpo: {"nome": "...", "email": "...", "password": "..."}
    dados = request.get_json()
    if colecao.find_one({"_id": dados["email"]}):
        return {"erro": "Já existe uma conta com esse email"}, 409
    colecao.insert_one({
        "_id": dados["email"],
        "nome": dados["nome"],
        "password": generate_password_hash(dados["password"]),  # guardada com hash
    })
    return {"mensagem": "Conta criada"}, 201


@app.post("/login")
def login():
    dados = request.get_json()
    utilizador = colecao.find_one({"_id": dados["email"]})
    if utilizador is None or not check_password_hash(utilizador["password"], dados["password"]):
        return {"erro": "Email ou password incorretos"}, 401
    token = jwt.encode(
        {"email": utilizador["_id"], "nome": utilizador["nome"],
         "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=2)},
        SEGREDO, algorithm="HS256")
    return {"token": token}


@app.get("/validar")
def validar():
    # Os outros serviços enviam o token em "Authorization: Bearer <token>"
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    try:
        dados = jwt.decode(token, SEGREDO, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return {"erro": "Token inválido"}, 401
    return {"email": dados["email"], "nome": dados["nome"]}


@app.get("/")
def pagina_inicial():
    return render_template("index.html")


if __name__ == "__main__":
    app.run(host="0.0.0.0")
