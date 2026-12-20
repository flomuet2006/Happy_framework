import sys, json
print("journal parasite sur stdout", flush=True)
sys.stderr.write("démarrage\n" * 5000); sys.stderr.flush()   # beaucoup de stderr : ne doit pas bloquer
OUTILS = [{"name": "chercherPage", "description": "Cherche une page Notion par son titre", "inputSchema": {"type": "object", "$schema": "x", "properties": {"titre": {"type": "string", "description": "Titre"}}, "required": ["titre"]}},
          {"name": "supprimer_page", "description": "Supprime une page", "annotations": {"destructiveHint": True}, "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}}}]
OUTILS += [{"name": f"outil_{i}", "description": f"Outil numéro {i} sur les factures clients", "inputSchema": {"type": "object"}} for i in range(14)]
for ligne in sys.stdin:
    m = json.loads(ligne)
    if "id" not in m: continue
    meth = m["method"]
    if meth == "initialize": r = {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}}, "serverInfo": {"name": "faux"}}
    elif meth == "tools/list":
        if not m["params"].get("cursor"): r = {"tools": OUTILS[:8], "nextCursor": "p2"}
        else: r = {"tools": OUTILS[8:]}
    elif meth == "tools/call":
        a = m["params"]
        if a["name"] == "chercherPage":
            print(json.dumps({"jsonrpc": "2.0", "method": "notifications/progress", "params": {}}), flush=True)
            r = {"content": [{"type": "text", "text": f"Page trouvée : « {a['arguments']['titre']} » (id 7)"}]}
        elif a["name"] == "outil_3": sys.exit(1)       # plantage
        else: r = {"content": [{"type": "text", "text": "refusé"}], "isError": True}
    else:
        print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "inconnu"}}), flush=True); continue
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": r}, ensure_ascii=False), flush=True)
