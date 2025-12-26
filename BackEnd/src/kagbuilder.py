from openai import OpenAI
import json
import logging
import os
from .template import*
from .database import Neo4jConnector

from dotenv import load_dotenv

load_dotenv()

# Access the variable
api_key = os.getenv("open_ai_key")
client=OpenAI(api_key)


class KAGBuilder:

    def __init__(self,llm,credentials_path,common_entity,common_relations,folder_path):
        self.model=llm
        self.entities={}
        self.relations={}

        self.prompts={"Chunk_prompt":CHUNK_PROMPT,"entities_relation":ENTITY_RELATION,"cypher_prompt":CYPHER_PROMPT}

        credentials = self.load_neo4j_credentials(credentials_path)

        NEO4J_URI = credentials.get("NEO4J_URI")
        NEO4J_USERNAME = credentials.get("NEO4J_USERNAME")
        NEO4J_PASSWORD = credentials.get("NEO4J_PASSWORD")

        self.database=Neo4jConnector(NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD)

        with open(common_entity,"r",encoding="utf-8") as f:
            self.common_entities=json.load(f)

        with open(common_relations,"r",encoding="utf-8") as f:
            self.common_relations=json.load(f)

        
        if not os.path.exists(folder_path):
            os.makedirs(folder_path)

        base_name = os.path.basename(folder_path)
        logs_path=os.path.join(folder_path,f"{base_name}.log")
        entities_path=os.path.join(folder_path,f"{base_name}_entities.json")
        cypher_query=os.path.join(folder_path,f"{base_name}_cypher.json")
        relations_path=os.path.join(folder_path,f"{base_name}_relations.json")



        if not os.path.exists(cypher_query):
            with open(cypher_query, "w", encoding="utf-8") as file:
                json.dump({}, file, indent=2, ensure_ascii=False)
            self.cypher = {}
        else:
            with open(cypher_query, "r", encoding="utf-8") as file:
                self.cypher = json.load(file)

        if not os.path.exists(entities_path): 
            with open(entities_path,"w",encoding="utf-8") as file:
                json.dump({},file, indent=2, ensure_ascii=False)
        else:
            with open(entities_path, "r", encoding="utf-8") as file:
                self.entities=json.load(file)

        if not os.path.exists(relations_path):
            with open(relations_path,"w",encoding="utf-8") as file:
                json.dump({},file, indent=2, ensure_ascii=False)
        else:
            with open(relations_path, "r", encoding="utf-8") as file:
                self.relations=json.load(file)

        
        self.entities_path=entities_path
        self.cypher_query=cypher_query
        self.relations_path=relations_path
        
        self.setup_logger(logs_path)


    def setup_logger(self,log_path):
        os.makedirs(os.path.dirname(log_path), exist_ok=True)


        for handler in logging.root.handlers[:]:
            logging.root.removeHandler(handler)

        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
            handlers=[
                logging.FileHandler(log_path, mode="a", encoding="utf-8"),
                logging.StreamHandler()
            ]
        )
        logging.info(f"Logger initialized. Logging to {log_path}")


    def load_neo4j_credentials(self,file_path):
        creds = {}
        with open(file_path, 'r') as f:
            for line in f:
                if '=' in line:
                    key, value = line.strip().split('=', 1)
                    creds[key.strip()] = value.strip().strip('"')
        return creds

    def get_chunk(self,text):

        response = client.responses.create(
            model=self.model,
            input=[
                {"role": "system","content": self.prompts["Chunk_prompt"]},
                {"role": "user","content": text},
            ],
        )
        response=response.output_text
        response=json.loads(response.strip().strip("'"))
        return response
    
    def entity_relation(self,data):
        
        self.prompts["entities_relation"]+=f"\nThese are the common entities\n{self.common_entities}\n These are the common relation\n {self.common_relations} "
        
        response = client.responses.create(
            model=self.model,
            input=[
                {"role": "system","content": self.prompts["entities_relation"]},
                {"role": "user","content": json.dumps(data, indent=2)},
            ],
        )
        response=response.output_text
        response=json.loads(response.strip().strip("'"))
        return response
    
    def generate_cypher(self,chunk):
        response = client.responses.create(
            model=self.model,
            input=[
                {"role": "system","content": self.prompts["cypher_prompt"]},
                {"role": "user","content": json.dumps(chunk, indent=2)},
            ],
        )
        response=response.output_text
        return response
    
    
    def filter_entity(self, entity_relations):

        logging.info("Filtering and updating entity references...")
        for chunk in entity_relations["chunks"]:
            for i, entity in enumerate(chunk["entities"]):
                name = entity["name"]
                if name in self.entities:
                    logging.info(f"Entity '{name}' already exists. Using stored version.")
                    chunk["entities"][i] = self.entities[name]
                else:
                    logging.info(f"New entity found: '{name}' — adding to storage.")
                    self.entities[name]=entity
                    
        with open(self.entities_path, 'w', encoding='utf-8') as f:
            json.dump(self.entities, f, indent=2, ensure_ascii=False)
            
        for chunk in entity_relations["chunks"]:
            for relation in chunk["relations"]:
                name=relation["relation"]
                self.relations[name]=relation

        with open(self.relations_path, 'w', encoding='utf-8') as f:
            json.dump(self.relations, f, indent=2, ensure_ascii=False)


        return entity_relations
    
    def add_bms(self, text_path):

        logging.info(f"Reading BMS text from: {text_path}")
        with open(text_path, "r", encoding="utf-8") as file:
            text = file.read()

        logging.info("Generating chunks from BMS text...")
        chunks = self.get_chunk(text)

        logging.info("Extracting entities and relations...")

        entity_relations = self.entity_relation(chunks)

        logging.info("Filtering extracted entities against existing store...")
        entity_relations = self.filter_entity(entity_relations)

        logging.info("Generating and executing Cypher queries...")
        for chunk in entity_relations["chunks"]:
            cypher = self.generate_cypher(chunk)
            self.cypher[chunk["id"]]=cypher

            self.database.run_query(cypher)

        self.database.close()
        with open(self.cypher_query,"w",encoding="utf-8") as f:
            json.dump(self.cypher,f,indent=2, ensure_ascii=False)
        
        logging.info("Graph writing completed, Cypher query saved and database session closed.")

        
