from openai import OpenAI
from groq import Groq
import json
import os
from .template import *
from .database import Neo4jConnector
from dotenv import load_dotenv

load_dotenv()

open_ai_key = os.getenv("open_ai_key")
groq_api_key=os.getenv("groq_api_key")
client=OpenAI(api_key=open_ai_key)
client_groq=Groq(api_key=groq_api_key)

def clean_and_print(raw_cypher: str):
    for line in raw_cypher.split("\\n"):
        print(line.strip())

class KAGSolver:

    def __init__(self,llm,folder_path,credentials_path,model):
        
        self.model=model
        self.llm=llm
        self.prompts={"LFPlanner_divider":LFPlanner_divider,"TripleExtractor":TripleExtractor,
                      "TripleRefiner":TripleRefiner,"Triple_to_query":Triple_to_query,
                      "generate_answer":generate_answer}
        
        credentials = self.load_neo4j_credentials(credentials_path)

        NEO4J_URI = credentials.get("NEO4J_URI")
        NEO4J_USERNAME = credentials.get("NEO4J_USERNAME")
        NEO4J_PASSWORD = credentials.get("NEO4J_PASSWORD")

        self.database=Neo4jConnector(NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD)

        self.entites={}
        self.relations={}

        base_name = os.path.basename(folder_path)
        entities_path=os.path.join(folder_path,f"{base_name}_entities.json")
        relations_path=os.path.join(folder_path,f"{base_name}_relations.json")

        with open(entities_path,"r",encoding="utf-8") as f:
            self.entites=json.load(f)

        with open(relations_path,"r",encoding="utf-8") as f:
            self.relations=json.load(f)

        self.refine_entity_relations()

    def load_neo4j_credentials(self,file_path):
        creds = {}
        with open(file_path, 'r') as f:
            for line in f:
                if '=' in line:
                    key, value = line.strip().split('=', 1)
                    creds[key.strip()] = value.strip().strip('"')
        return creds

    def refine_entity_relations(self):

        for key in self.entites:
            self.entites[key].pop("summary",None)
            self.entites[key].pop("description",None)
            self.entites[key].pop("semanticType",None)
            self.entites[key].pop("spgClass",None)

        for key in self.relations:
            self.relations[key].pop("source",None)
            self.relations[key].pop("target",None)

    def call_groq(self,prompt, user_input):

        collected = ""
        completion = client_groq.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_input}
            ],
            temperature=0.2,
            max_completion_tokens=8192,
            top_p=0.2,
            stream=True,
            stop=None,
        )
        for chunk in completion:
            part = chunk.choices[0].delta.content or ""
            collected += part
        return collected
    
    def call_gpt(self,prompt,user_input):
        raw = client.responses.create(
            model=self.model,
            input=[
                {"role": "system","content": prompt},
                {"role": "user","content": user_input},
            ],
        )
        answer=raw.output_text
        final_answer=json.loads(answer.strip().strip("'"))
        return final_answer
    
    def LFPlanner(self,query):

        self.prompts["TripleRefiner"]+=f"\nThese are entities\n{self.entites}\n These are relation \n{self.relations}"

        if self.llm=="gpt":
            requiremts_dict=self.call_gpt(self.prompts["LFPlanner_divider"],query)
   
            triple=self.call_gpt(self.prompts["TripleExtractor"],json.dumps(requiremts_dict, indent=2))

            lf_list=self.call_gpt(self.prompts["TripleRefiner"],json.dumps(triple, indent=2))

            return lf_list
        
        elif self.llm=="groq":
            requiremts_text = self.call_groq(self.prompts["LFPlanner_divider"], query)

            requiremts_dict = json.loads(requiremts_text.strip().strip("'"))

            triple_text = self.call_groq(self.prompts["TripleExtractor"], json.dumps(requiremts_dict, indent=2))

            triple = json.loads(triple_text.strip().strip("'"))
            
            updated_triple_text = self.call_groq(self.prompts["TripleRefiner"], json.dumps(triple, indent=2))

            lf_list = json.loads(updated_triple_text.strip().strip("'"))

            return lf_list
    
    def Reasoner(self,lf_list):
        triple=f"{lf_list}"
        response=client.responses.create(
            model=self.model,
            input=[
                {"role": "system","content": self.prompts["Triple_to_query"]},
                {"role": "user","content": triple},
            ]
        )
        
        response=response.output_text
        print(response)
        response=json.loads(response.strip().strip("'"))
       
        CASE=response["CASE"]
        triplet=response["triple"]
        if CASE==1:
            cypher = f"MATCH (source)-[:{triplet[1]}]->(target {{name: '{triplet[2]}'}}) RETURN source.name"
        elif CASE==2:
            cypher = f"MATCH (source {{name: '{triplet[0]}'}})-[:{triplet[1]}]->(target) RETURN target.name"
        elif CASE==3:
            cypher = f"""
                MATCH (source {{name: '{triplet[0]}'}})-[:{triplet[1]}]->(target {{name: '{triplet[2]}'}})
                RETURN COUNT(*) > 0 AS exists
                """.strip()
        answer_sub=self.database.run_query(cypher)
        retrieve_sub=[]
       
        for node in answer_sub:
            name=node["source.name"]
            cypher = f"""
            MATCH (e {{name: "{name}"}})-[:mentioned_in]->(chunk:Chunk)
            RETURN chunk.text
            """
            retrieve_sub.append([name,self.database.run_query(cypher)])

        return retrieve_sub
    
    def Generate(self,query,memory):

        user_input=f"This is user question\n{query}\n This is memory\n {memory}\n"
        response=client.responses.create(
            model=self.model,
            input=[
                {"role": "system","content": self.prompts["generate_answer"]},
                {"role": "user","content": user_input},
            ]
        )
        response=response.output_text

        return response


    def get_answer(self,query):

        memory=[]
        lf_list=self.LFPlanner(query)["triplets"]
        # print("lf_list",lf_list)
        
        for lf_subquery in lf_list:
            retrieve_sub=self.Reasoner(lf_subquery)
            memory.append([lf_subquery,retrieve_sub])

        final_answer=self.Generate(query,memory)
        # print(memory)
        return final_answer
        

        
# if __name__=="__main__":
#     parser=argparse.ArgumentParser(description="BMS")

#     parser.add_argument("--llm",type=str,required=True,help="What you prefer GPT or Grok")
#     parser.add_argument("--model",type=str,required=True,help="Which model")
#     parser.add_argument("--folder_path",type=str,required=True,help="Please provide entites and relations")
#     parser.add_argument("--credentials_path",type=str,required=True,help="Please provide Neo4j Graph database credentials")
#     parser.add_argument("--query",type=str,required=True,help="Ask a question ")

#     args=parser.parse_args()

#     Solver=KAGSolver(
#         llm=args.llm,
#         model=args.model,
#         folder_path=args.folder_path,
#         credentials_path=args.credentials_path,
#         )

#     clean_and_print(Solver.get_answer(args.query))


def answer_query(query):
    llm="gpt"
    model="gpt-4.1-2025-04-14"
    folder_path="D:\Desktop\Projects\Chatbot\BackEnd\Database"
    credentials_path="D:\Desktop\Projects\BMS\Credentials\\Neo4j-db7acf96-Created-2025-07-13.txt"

    Solver=KAGSolver(
        llm=llm,
        model=model,
        folder_path=folder_path,
        credentials_path=credentials_path,
    )

    return Solver.get_answer(query)


    #python kagsolver.py --llm "gpt" --model "gpt-4.1-2025-04-14" --folder_path "D:\Desktop\Projects\BMS\Database" --credentials_path "D:\Desktop\Projects\BMS\Credentials\\Neo4j-db7acf96-Created-2025-07-13.txt" --query "Give me BMS which supports current rating of 80-200A , UART communication, overvoltage,undervoltage, common port"