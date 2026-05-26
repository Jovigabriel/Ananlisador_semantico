import sys
from lexico import lexer
from parser import parser

# --- ESTRUTURAS DE DADOS DO AMBIENTE ---

class MetodoDescritor:
    def __init__(self, tipo_retorno, tipo_parametro=None):
        self.tipo_retorno = tipo_retorno
        if tipo_parametro is None:
            self.tipo_parametro = []
        else:
            self.tipo_parametro = tipo_parametro

    def __repr__(self):
        return f"Parametros: {self.tipo_parametro} /// Retorno: {self.tipo_retorno}"

class ClasseDescritor:
    def __init__(self, nome, nome_mae=None):
        self.nome = nome
        self.nome_mae = nome_mae
        self.atributos = {} 
        self.metodos = {}   

    def __repr__(self):
        return f"Classe {self.nome} (Herda de {self.nome_mae})"


# --- ANALISADOR SEMÂNTICO ---

class AnalisadorSemantico:

    def __init__(self, arvore_sintatica):
        self.arvore = arvore_sintatica
        self.tabela_classes = {}
        self.escopo_atual = []
        self.inicializar_classes_basicas()

    def inicializar_classes_basicas(self):
        # Object
        obj = ClasseDescritor("Object")
        obj.metodos["abort"] = MetodoDescritor("Object")
        obj.metodos["type_name"] = MetodoDescritor("String")
        obj.metodos["copy"] = MetodoDescritor("SELF_TYPE")
        self.tabela_classes["Object"] = obj

        # IO
        io = ClasseDescritor("IO", "Object")
        io.metodos["out_string"] = MetodoDescritor("SELF_TYPE", ["String"])
        io.metodos["out_int"] = MetodoDescritor("SELF_TYPE", ["Int"])
        io.metodos["in_string"] = MetodoDescritor("String")
        io.metodos["in_int"] = MetodoDescritor("Int")
        self.tabela_classes["IO"] = io

        # Int, String, Bool
        self.tabela_classes["Int"] = ClasseDescritor("Int", "Object")
        str_class = ClasseDescritor("String", "Object")
        str_class.metodos["length"] = MetodoDescritor("Int")
        str_class.metodos["concat"] = MetodoDescritor("String", ["String"])
        str_class.metodos["substr"] = MetodoDescritor("String", ["Int", "Int"])
        self.tabela_classes["String"] = str_class
        self.tabela_classes["Bool"] = ClasseDescritor("Bool", "Object")


    def analisar(self):
        if self.arvore and self.arvore[0] == "PROGRAMA":
            lista_classes = self.arvore[1]
            
            # Passagem 1: Coleta de Assinaturas e Herança
            for classe in lista_classes:
                self.registrar_classe(classe)
            print(f"Classes registradas: {list(self.tabela_classes.keys())}\n")
            
            self.validar_main()
            self.verificar_ciclos()
            
            # Passagem 2: Checagem do corpo dos métodos
            self.checar_tipos(lista_classes)
        else:
            print("[ERRO SEMÂNTICO] Estrutura do programa inválida.")
            sys.exit(1)


    def registrar_classe(self, classe):
        linha_classe = classe[1]
        nome = classe[2] 
        heranca = classe[3]

        if heranca[0] == "SEM HERANÇA":
            nome_mae = "Object"
        else:
            nome_mae = heranca[1]

        if nome in ["Object", "Int", "String", "Bool", "IO", "SELF_TYPE"]:
            print(f"[ERRO SEMANTICO] (Linha {linha_classe}) Tentativa de redefinir classe básica: {nome}")
            return
            
        if nome in self.tabela_classes:
            print(f"[ERRO SEMANTICO] (Linha {linha_classe}) Classe '{nome}' já existente.")
            return

        if nome_mae not in self.tabela_classes:
            print(f"[ERRO SEMANTICO] (Linha {linha_classe}) Herança de classe inexistente: '{nome_mae}'.")
            return

        if nome_mae in ["Int", "String", "Bool"]:
            print(f"[ERRO SEMANTICO] (Linha {linha_classe}) Herança de classe proibida: '{nome_mae}'.")
            return

        nova_classe = ClasseDescritor(nome, nome_mae)
        mae_descritor = self.tabela_classes[nome_mae]
        nova_classe.atributos = mae_descritor.atributos.copy()
        nova_classe.metodos = mae_descritor.metodos.copy()
        
        lista_features = classe[4][1]
        
        for feature in lista_features:
            linha_feature = feature[1]

            if feature[0] == "ATRIBUTO": 
                nome_atributo = feature[2]
                tipo_atributo = feature[3][1]

                if nome_atributo == "self":
                    print(f"[ERRO SEMANTICO] (Linha {linha_feature}) Nome de atributo 'self' inválido.")
                    return 
                
                if nome_atributo in nova_classe.atributos:
                    print(f"[ERRO SEMANTICO] (Linha {linha_feature}) Atributo '{nome_atributo}' redefinido.")
                    return 
                
                nova_classe.atributos[nome_atributo] = tipo_atributo

            elif feature[0] == "FUNÇÃO":
                nome_metodo = feature[2]
                lista_parametros = feature[3][1]
                tipo_retorno_metodo = feature[4][1]
                
                tipo_parametros = [i[2][1] for i in lista_parametros]
                novo_metodo = MetodoDescritor(tipo_retorno_metodo, tipo_parametros)

                if nome_metodo in nova_classe.metodos:
                    metodo_antigo = nova_classe.metodos[nome_metodo]
                    if (metodo_antigo.tipo_retorno != novo_metodo.tipo_retorno) or (metodo_antigo.tipo_parametro != novo_metodo.tipo_parametro):
                        print(f"[ERRO SEMANTICO] (Linha {linha_feature}) Método '{nome_metodo}' com assinatura diferente da mãe.")
                        return

                nova_classe.metodos[nome_metodo] = novo_metodo
            
        self.tabela_classes[nome] = nova_classe

   
    def validar_main(self):
        
        #  Verifica se a classe Main existe
        if "Main" not in self.tabela_classes:
            print("[ERRO SEMANTICO] O programa precisa ter uma classe 'Main'.")
            sys.exit(1) # Aborta o compilador
            
        classe_main = self.tabela_classes["Main"]
        
        #  Verifica se o método 'main' existe dentro da classe Main
        if "main" not in classe_main.metodos:
            print("[ERRO SEMANTICO] A classe 'Main' precisa ter um método 'main'.")
            sys.exit(1)
            
        metodo_main = classe_main.metodos["main"]
        
        #  Verifica se o método 'main' exige parâmetros (ele não pode ter nenhum)
        if len(metodo_main.tipo_parametro) > 0:
            print("[ERRO SEMANTICO] O método 'main' da classe 'Main' não deve receber parâmetros.")
            sys.exit(1)

    def verificar_ciclos(self):
        for nome_classe in self.tabela_classes:
            # Classes nativas já foram testadas por nós e estão seguras
            if nome_classe in ["Object", "IO", "Int", "String", "Bool"]:
                continue 
                
            caminho = []
            atual = nome_classe
            
            while atual != "Object" and atual is not None:
                # Se a classe atual já foi visitada neste caminho, é um ciclo!
                if atual in caminho:
                    caminho.append(atual) # Adiciona só para fechar o desenho do loop
                    rota = " -> ".join(caminho) # Desenha a setinha bonitinha
                    print(f"[ERRO SEMANTICO] Herança circular detectada: {rota}")
                    sys.exit(1) # Aborta o compilador
                    
                caminho.append(atual)
                
                # Sobe para a classe mãe
                descritor = self.tabela_classes.get(atual)
                if descritor:
                    atual = descritor.nome_mae
                else:
                    break
   
    # --- ESCOPO E TIPOS ---

    def entrar_escopo(self):
        self.escopo_atual.append({})

    def sair_escopo(self):
        self.escopo_atual.pop()

    def adicionar_variavel(self, nome, tipo):
        dicionario = self.escopo_atual[-1]
        dicionario[nome] = tipo

    def buscar_variavel(self, nome, nome_classe_atual):
        for escopo in reversed(self.escopo_atual):
            if nome in escopo:
                return escopo[nome]
        if nome == "self":
            return "SELF_TYPE"
        classe_descritor = self.tabela_classes.get(nome_classe_atual)
        if classe_descritor and nome in classe_descritor.atributos:
            return classe_descritor.atributos[nome]
        return None

    def conforma(self, tipo_filho, tipo_mae): 
        if tipo_filho == tipo_mae or tipo_mae == "Object":
            return True
        if tipo_filho not in self.tabela_classes:
            return False
        atual = tipo_filho
        while atual != "Object" and atual is not None:
            descritor = self.tabela_classes.get(atual)
            if not descritor: break
            atual = descritor.nome_mae
            if atual == tipo_mae: return True
        return False

    def juncao_tipos(self, tipo1, tipo2):
        if tipo1 == tipo2: return tipo1
        caminho_tipo1 = [tipo1]
        atual = tipo1
        while atual != "Object":
            desc = self.tabela_classes.get(atual)
            if not desc or not desc.nome_mae:
                caminho_tipo1.append("Object")
                break
            atual = desc.nome_mae
            caminho_tipo1.append(atual)
            
        atual = tipo2
        while atual is not None:
            if atual in caminho_tipo1: return atual
            desc = self.tabela_classes.get(atual)
            if not desc: break
            atual = desc.nome_mae
        return "Object"

    # --- AVALIAÇÃO DE MÉTODOS E EXPRESSÕES ---

    def checar_tipos(self, lista_classes):
        for classe in lista_classes:
            nome_classe = classe[2] 

            if nome_classe not in self.tabela_classes:
                continue

            lista_features = classe[4][1]
            for feature in lista_features:
                linha_feature = feature[1]

                if feature[0] == "FUNÇÃO":
                    nome_metodo = feature[2]
                    lista_parametros = feature[3][1]
                    tipo_retorno_metodo = feature[4][1]
                    corpo = feature[5][1] 

                    self.entrar_escopo()
                    tem_erro = False

                    for parametro in lista_parametros:
                        if parametro[1] == "self":
                            print(f"[ERRO SEMANTICO] (Linha {feature[1]}) Parâmetro 'self' inválido no método '{nome_metodo}'.")
                            tem_erro = True
                            continue
                        self.adicionar_variavel(parametro[1], parametro[2][1])
                    
                    if not tem_erro:
                        tipo_inferido = self.checar_expressao(corpo, nome_classe)
                        if tipo_inferido != "Object":
                            if not self.conforma(tipo_inferido, tipo_retorno_metodo):
                                print(f"[ERRO SEMANTICO] (Linha {linha_feature}) Método '{nome_metodo}': Retorno '{tipo_inferido}' incompatível com '{tipo_retorno_metodo}'.")
                    
                    self.sair_escopo()

                elif feature[0] == "ATRIBUTO" and len(feature) == 5:
                    nome_attr = feature[2]
                    tipo_declarado = feature[3][1]
                    expr_inicial = feature[4][1]
                    
                    self.entrar_escopo()
                    tipo_inferido = self.checar_expressao(expr_inicial, nome_classe)
                    
                    if tipo_inferido != "Object":
                        if not self.conforma(tipo_inferido, tipo_declarado):
                            print(f"[ERRO SEMANTICO] (Linha {linha_feature}) Atributo '{nome_attr}': Inicialização '{tipo_inferido}' incompatível com '{tipo_declarado}'.")
                    self.sair_escopo()


    def checar_expressao(self, expr, nome_classe_atual):
        if not isinstance(expr, tuple): return "Object"
        tipo_no = expr[0]

        if tipo_no == "INTEIRO": return "Int"
        elif tipo_no == "STRING": return "String"
        elif tipo_no == "BOOLEANO": return "Bool"
        
        elif tipo_no == "VARIAVEL":
            linha = expr[1]
            nome_variavel = expr[2]
            tipo_variavel = self.buscar_variavel(nome_variavel, nome_classe_atual)
            if tipo_variavel is None:
                print(f"[ERRO SEMANTICO] (Linha {linha}) Variável '{nome_variavel}' não declarada.")
                return "Object" 
            return tipo_variavel
        
        elif tipo_no in ["SOMA", "SUBTRAÇÃO", "MULTIPLICAÇÃO", "DIVISÃO"]:
            linha = expr[1]
            tipo_esq = self.checar_expressao(expr[2], nome_classe_atual)
            tipo_dir = self.checar_expressao(expr[3], nome_classe_atual)
            if tipo_esq != "Int" or tipo_dir != "Int":
                print(f"[ERRO SEMANTICO] (Linha {linha}) Operação '{tipo_no}' exige inteiros.") 
            return "Int" 
        
        elif tipo_no == "NEGAÇÃO NUMÉRICA":
            linha = expr[1]
            if self.checar_expressao(expr[2], nome_classe_atual) != "Int":
                print(f"[ERRO SEMANTICO] (Linha {linha}) Operador '~' exige inteiro.")          
            return "Int"
      
        elif tipo_no == "NÃO LÓGICO":
            linha = expr[1]
            if self.checar_expressao(expr[2], nome_classe_atual) != "Bool":
                print(f"[ERRO SEMANTICO] (Linha {linha}) Operador 'not' exige booleano.")
            return "Bool"

        elif tipo_no == "ISVOID":
            self.checar_expressao(expr[2], nome_classe_atual) 
            return "Bool"

        elif tipo_no in ["MENOR QUE", "MENOR OU IGUAL"]:
            linha = expr[1]
            tipo_esq = self.checar_expressao(expr[2], nome_classe_atual)
            tipo_dir = self.checar_expressao(expr[3], nome_classe_atual)
            if tipo_esq != "Int" or tipo_dir != "Int":
                print(f"[ERRO SEMANTICO] (Linha {linha}) Comparação exige dois inteiros.")
            return "Bool"

        elif tipo_no == "IGUAL":
            linha = expr[1]
            tipo_esq = self.checar_expressao(expr[2], nome_classe_atual)
            tipo_dir = self.checar_expressao(expr[3], nome_classe_atual)
            basicos = ["Int", "String", "Bool"]
            if (tipo_esq in basicos or tipo_dir in basicos) and (tipo_esq != tipo_dir):
                print(f"[ERRO SEMANTICO] (Linha {linha}) Tipos básicos incompatíveis na igualdade.")
            return "Bool"
        
        elif tipo_no == "ATRIBUIÇÃO":
            linha = expr[1]
            nome_var = expr[2] 
            expr_valor = expr[3]
            if nome_var == "self":
                print(f"[ERRO SEMANTICO] (Linha {linha}) Atribuição a 'self' inválida.")
                return "Object"
            tipo_esperado = self.buscar_variavel(nome_var, nome_classe_atual)
            if tipo_esperado is None:
                print(f"[ERRO SEMANTICO] (Linha {linha}) Variável '{nome_var}' não declarada.")
                return "Object"
            tipo_real = self.checar_expressao(expr_valor, nome_classe_atual)
            if not self.conforma(tipo_real, tipo_esperado):
                print(f"[ERRO SEMANTICO] (Linha {linha}) Atribuição incompatível na variável '{nome_var}'.")
            return tipo_real

        elif tipo_no == "BLOCO":
            tipo_final = "Object"
            for exp in expr[2]:
                tipo_final = self.checar_expressao(exp, nome_classe_atual)
            return tipo_final

        elif tipo_no == "WHILE":
            linha = expr[1]
            if self.checar_expressao(expr[2][1], nome_classe_atual) != "Bool":
                print(f"[ERRO SEMANTICO] (Linha {linha}) Condição do 'while' deve ser Bool.")
            self.checar_expressao(expr[3][1], nome_classe_atual) 
            return "Object"

        elif tipo_no == "IF":
            linha = expr[1]
            if self.checar_expressao(expr[2][1], nome_classe_atual) != "Bool":
                print(f"[ERRO SEMANTICO] (Linha {linha}) Condição do 'if' deve ser Bool.")
            tipo_then = self.checar_expressao(expr[3][1], nome_classe_atual)
            tipo_else = self.checar_expressao(expr[4][1], nome_classe_atual)
            return self.juncao_tipos(tipo_then, tipo_else)

        elif tipo_no == "LET":
            self.entrar_escopo()
            linha_let = expr[1]
            for decl in expr[2][1]:
                linha_decl = decl[1]
                nome_var = decl[2][1]
                tipo_decl = decl[3][1]
                if nome_var == "self":
                    print(f"[ERRO SEMANTICO] (Linha {linha_decl}) 'self' inválido no let.")
                    continue
                if tipo_decl not in self.tabela_classes and tipo_decl != "SELF_TYPE":
                    print(f"[ERRO SEMANTICO] (Linha {linha_decl}) Tipo '{tipo_decl}' inexistente no let.")
                if len(decl) == 5:
                    tipo_real = self.checar_expressao(decl[4][1], nome_classe_atual)
                    if not self.conforma(tipo_real, tipo_decl):
                        print(f"[ERRO SEMANTICO] (Linha {linha_decl}) Inicialização let incompatível.")
                self.adicionar_variavel(nome_var, tipo_decl)
            tipo_corpo = self.checar_expressao(expr[3][1], nome_classe_atual)
            self.sair_escopo()
            return tipo_corpo
        
        elif tipo_no == "NEW":
            linha = expr[1]
            tipo_novo = expr[2] 
            if tipo_novo not in self.tabela_classes and tipo_novo != "SELF_TYPE":
                print(f"[ERRO SEMANTICO] (Linha {linha}) Instanciação de tipo desconhecido '{tipo_novo}'.")
            return tipo_novo

        elif tipo_no == "CASE":
            linha_case = expr[1]
            self.checar_expressao(expr[2][1], nome_classe_atual) 
            tipos_retorno = []
            
            #  Lista para rastrear os tipos de cada ramo 
            tipos_vistos = [] 
            
            for ramo in expr[3][1]:
                linha_ramo = ramo[1]
                tipo_ramo = ramo[3][1]
                
                # Validação da regra: Tipos únicos no Case
                if tipo_ramo in tipos_vistos:
                    print(f"[ERRO SEMANTICO] (Linha {linha_ramo}) Tipo '{tipo_ramo}' duplicado em ramos do case.")
                else:
                    tipos_vistos.append(tipo_ramo)
                
                self.entrar_escopo()
                self.adicionar_variavel(ramo[2][1], tipo_ramo)
                tipos_retorno.append(self.checar_expressao(ramo[4][1], nome_classe_atual))
                self.sair_escopo()
                
            tipo_final = tipos_retorno[0]
            if len(tipos_retorno) > 1:
                for t in tipos_retorno[1:]:
                    tipo_final = self.juncao_tipos(tipo_final, t)
            return tipo_final

        elif tipo_no in ["CHAMADA DE FUNÇÃO", "CHAMADA DE MÉTODO", "CHAMADA ESTÁTICA"]:
            linha = expr[1]
            
            if tipo_no == "CHAMADA DE FUNÇÃO":
                tipo_obj = nome_classe_atual
                nome_metodo = expr[2][1]
                args_ast = expr[3][1]
            else:
                tipo_obj = self.checar_expressao(expr[2][1], nome_classe_atual)
                if tipo_obj == "SELF_TYPE": tipo_obj = nome_classe_atual 
                if tipo_no == "CHAMADA DE MÉTODO":
                    nome_metodo = expr[3][1]
                    args_ast = expr[4][1]
                else: 
                    tipo_estatico = expr[3][1]
                    if not self.conforma(tipo_obj, tipo_estatico):
                        print(f"[ERRO SEMANTICO] (Linha {linha}) Objeto '{tipo_obj}' incompatível com tipo estático '{tipo_estatico}'.")
                    tipo_obj = tipo_estatico 
                    nome_metodo = expr[4][1]
                    args_ast = expr[5][1]

            descritor_classe = self.tabela_classes.get(tipo_obj)
            if not descritor_classe:
                print(f"[ERRO SEMANTICO] (Linha {linha}) Chamada em tipo desconhecido '{tipo_obj}'.")
                return "Object"
                
            metodo_desc = descritor_classe.metodos.get(nome_metodo)
            if not metodo_desc:
                print(f"[ERRO SEMANTICO] (Linha {linha}) Método '{nome_metodo}' não encontrado em '{tipo_obj}'.")
                return "Object"

            if len(args_ast) != len(metodo_desc.tipo_parametro):
                print(f"[ERRO SEMANTICO] (Linha {linha}) Argumentos incorretos para '{nome_metodo}'.")
            else:
                for i in range(len(args_ast)):
                    tipo_arg_passado = self.checar_expressao(args_ast[i], nome_classe_atual)
                    tipo_esperado = metodo_desc.tipo_parametro[i]
                    if not self.conforma(tipo_arg_passado, tipo_esperado):
                        print(f"[ERRO SEMANTICO] (Linha {linha}) Argumento incompatível na chamada '{nome_metodo}'.")

            if metodo_desc.tipo_retorno == "SELF_TYPE": return tipo_obj
            return metodo_desc.tipo_retorno
       
        return "Object"
        

# --- EXECUÇÃO PRINCIPAL ---
if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Uso correto: python semantico.py <arquivo.cl>")
        sys.exit(1)

    nome_arquivo = sys.argv[1]
    if not nome_arquivo.endswith('.cl'):
        print(f"ERRO: O arquivo '{nome_arquivo}' não é do tipo .cl")
        sys.exit(1)

    try:
        with open(nome_arquivo, 'r', encoding='utf-8') as arquivo:
            codigo_cool = arquivo.read()
    except FileNotFoundError:
        print(f"[ERRO] Arquivo '{nome_arquivo}' não encontrado.")
        sys.exit(1)
        
    print(f"Compilando: {nome_arquivo}...\n")
    arvore_sintatica = parser.parse(codigo_cool, lexer=lexer.clone())
    
    if arvore_sintatica:
        analisador = AnalisadorSemantico(arvore_sintatica)
        analisador.analisar()