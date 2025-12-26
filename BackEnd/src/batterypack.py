from openai import OpenAI
from groq import Groq
import json
import os
from .template import *
from .database import Neo4jConnector
from dotenv import load_dotenv
from .PrismaticCAD import PrismaticPackCAD
from .CylindericalCAD import CylindricalPackCAD
import re
import math

load_dotenv()

openai_api_key = os.getenv("OPENAI_API_KEY")
groq_api_key = os.getenv("GROQ_API_KEY")
client = OpenAI(api_key=openai_api_key)
client_groq = Groq(api_key=groq_api_key)

class BatteryPack:

    def __init__(self,llm,folder_path,credentials_path,model):
        
        self.model=model
        self.llm=llm
        self.prompts={"LFPlanner_divider":LFPlanner_divider,"TripleExtractor":TripleExtractor,
                      "TripleRefiner":TripleRefiner,"Triple_to_query":Triple_to_query,
                      "generate_answer":generate_answer,"cell_level_requirements":CellPackRequirementSplitter}
        
        credentials = self.load_neo4j_credentials(credentials_path)

        NEO4J_URI = credentials.get("NEO4J_URI")
        NEO4J_USERNAME = credentials.get("NEO4J_USERNAME")
        NEO4J_PASSWORD = credentials.get("NEO4J_PASSWORD")

        self.database=Neo4jConnector(NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD)

        self.entites={}
        self.relations={}
        self.relation_to_entity={}

        base_name = os.path.basename(folder_path)
        relation_to_entity_path=os.path.join(folder_path,f"{base_name}_relation_to_entity.json")
        entities_path=os.path.join(folder_path,f"{base_name}_entities.json")
        relations_path=os.path.join(folder_path,f"{base_name}_relations.json")

        with open(entities_path,"r",encoding="utf-8") as f:
            self.entites=json.load(f)

        with open(relations_path,"r",encoding="utf-8") as f:
            self.relations=json.load(f)

        with open(relation_to_entity_path,"r",encoding="utf-8") as f:
            self.relation_to_entity=json.load(f)

        # self.refine_entity_relations()

    def load_neo4j_credentials(self,file_path):
        creds = {}
        with open(file_path, 'r') as f:
            for line in f:
                if '=' in line:
                    key, value = line.strip().split('=', 1)
                    creds[key.strip()] = value.strip().strip('"')
        return creds

    # def refine_entity_relations(self):

    #     for key in self.entites:
    #         self.entites[key].pop("summary",None)
    #         self.entites[key].pop("description",None)
    #         self.entites[key].pop("semanticType",None)
    #         self.entites[key].pop("spgClass",None)

    #     for key in self.relations:
    #         self.relations[key].pop("source",None)
    #         self.relations[key].pop("target",None)

    def call_groq(self,prompt, user_input):

        collected = ""
        completion = client_groq.chat.completions.create(
            model="llama3-70b-8192",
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
    
    def safe_json_loads(self,text):

        if not text or not text.strip():
            return None

        t = text.strip()

        # Remove markdown fences ```json ... ```
        if t.startswith("```"):
            t = t.strip("`")
            t = t.replace("json", "", 1).strip()

        # Remove surrounding quotes
        if (t.startswith('"') and t.endswith('"')) or (t.startswith("'") and t.endswith("'")):
            t = t[1:-1].strip()

        # Try direct load
        try:
            return json.loads(t)
        except:
            pass

        # Try extracting first {...} or [...]
        match = re.search(r"(\{.*\}|\[.*\])", t, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except:
                pass

        # If not valid JSON → return raw text
        return t

    def call_gpt(self,prompt,user_input):

        raw = client.responses.create(
            model=self.model,
            input=[
                {"role": "system","content": prompt},
                {"role": "user","content": user_input},
            ],
        )
        answer=raw.output_text
        return self.safe_json_loads(answer)
        # if answer.startswith("'") and answer.endswith("'"):
        #     final_answer=json.loads(answer.strip().strip("'"))
        # else:
        #     final_answer=json.loads(answer)
        # return final_answer
    
    def LFPlanner(self,query):

        self.prompts["TripleRefiner"]+=f"\nThese are entities\n{self.entites}\n These are relation \n{self.relations}"
        total_requirements=self.query_diifferntiator(query);
        cell_level_requirements=total_requirements["Cell_Level_Requirements"]

        if self.llm=="gpt":
            requiremts_dict=self.call_gpt(self.prompts["LFPlanner_divider"],json.dumps(cell_level_requirements, indent=2))
   
            print(requiremts_dict)
            triple=self.call_gpt(self.prompts["TripleExtractor"],json.dumps(requiremts_dict, indent=2))

            print(triple)
            lf_list=self.call_gpt(self.prompts["TripleRefiner"],json.dumps(triple, indent=2))
            print(lf_list)
            # print
            return lf_list,total_requirements
        
        elif self.llm=="groq":
            requiremts_text = self.call_groq(self.prompts["LFPlanner_divider"], query)
            print(requiremts_text)
            requiremts_dict = json.loads(requiremts_text.strip().strip("'"))

            triple_text = self.call_groq(self.prompts["TripleExtractor"], json.dumps(requiremts_dict, indent=2))
            print(triple_text)
            triple = json.loads(triple_text.strip().strip("'"))
            
            updated_triple_text = self.call_groq(self.prompts["TripleRefiner"], json.dumps(triple, indent=2))
            print(updated_triple_text)
            lf_list = json.loads(updated_triple_text.strip().strip("'"))

            return lf_list   
    
    def check_numerical_triplet(self,triplet):
        prompt = """
         You will get an Object (the value part of a triplet). Your task is:

        1. Check if the Object contains a numeric value  
        - Numeric values can appear with units (e.g., "3.7V", "120Ah", "25°C", "1C", "2000 cycles").  
        - If the Object contains no digits at all (e.g., "LiFePO4", "Cylindrical"), return: {"case": 0}.

        2. If numeric, determine the CASE:

        CASE 1: Exact value  
        - The Object represents a single numeric value (even with unit text).  
        - Examples: "3.7V", "120Ah", "1C", "25°C", "2000 cycles".  
        - Return: {"case": 1, "value": "<object_as_string>","unit":""}

        CASE 2: Nearly equal / approximate  
        - The Object uses "~X" or "X±Y".  
        - If ±Y is given, use it. If only "~X", use a default tolerance of ±0.05.  
        - Examples: "~3.7V", "3.7±0.05V", "~25°C".  
        - Return: {"case": 2, "min_value": "<lower_bound_with_unit>", "max_value": "<upper_bound_with_unit>","unit":""}

        CASE 3: Range  
        - The Object is expressed as a range ("50-70", "50 to 70", "10–15C").  
        - Examples: "50-70Ah", "10–15C", "0 to 45°C".  
        - Return: {"case": 3, "min_value": "<lower_bound_with_unit>", "max_value": "<upper_bound_with_unit>","unit":""}

        ---

        Examples:

        Input: "3.7V"  
        Output: {"case": 1, "value": 3.7,"unit":"V"}

        Input: "~3.7V"  
        Output: {"case": 2, "min_value": 3.65, "max_value": 3.75,"unit":"V"}

        Input: "3.7±0.05V"  
        Output: {"case": 2, "min_value": 3.65, "max_value": 3.75,"unit":"V"}

        Input: "50-70Ah"  
        Output: {"case": 3, "min_value": 50, "max_value": 70,"unit":"Ah"}

        Input: "0 to 45°C"  
        Output: {"case": 3, "min_value": 0, "max_value": 45°C,"unit":"°C"}

        Input: "1C"  
        Output: {"case": 1, "value": 1,"unit","C"}

        Input: "LiFePO4"  
        Output: {"case": 0}



        """

        # check if triplet is numerical
        # if yes then check for CASE 1,2,3
        # return CASE number and triplet
        casee=self.call_gpt(prompt,str(triplet))
        return casee
    
    def query_diifferntiator(self,query):
        requirements=self.call_gpt(self.prompts["cell_level_requirements"],query)

        return requirements

    def normalize_cell(self, node):
        cleaned = {}

        for key, value in node.items():

            # CASE 1: value is a dict -> remove unwanted metadata fields
            if isinstance(value, dict):
                cleaned[key] = {
                    k: v for k, v in value.items()
                    if k not in ["name", "description", "semanticType", "spgClass"]
                }

            # CASE 2: simple field like "cell": "Cell 10 ..."
            else:
                cleaned[key] = value

        return cleaned

    def safe_float(self,x):
        try:
            return float(x)
        except:
            # remove non-numeric characters like "mm", spaces, commas, etc.
            cleaned = ''.join(ch for ch in str(x) if (ch.isdigit() or ch == '.' or ch == '-'))
            return float(cleaned) if cleaned else 0.0


    def design_battery_pack(self,filtered_cells,pack_requirements):

        required_capacity=int(re.findall(r"\d+", pack_requirements["total_capacity"])[0])
        required_voltage=int(re.findall(r"\d+", pack_requirements["total_voltage"])[0])
        required_length=int(re.findall(r"\d+", pack_requirements["length"])[0])
        required_width=int(re.findall(r"\d+", pack_requirements["breadth"])[0])
        required_height=int(re.findall(r"\d+", pack_requirements["height"])[0])

        feasible_packs = [] 
        total_volume=required_length*required_width*required_height
        minimum_volume=0.75*total_volume
        print(minimum_volume)
        for cell in filtered_cells:
            rated_capacity=cell["HAS_RATED_CAPACITY"]
            if rated_capacity["exact"]!='':
                rated_capacity=rated_capacity["exact"]
            elif rated_capacity["min"]!='':
                rated_capacity=rated_capacity["min"]
            else:
                rated_capacity=rated_capacity["max"]

            rated_voltage=cell["HAS_NOMINAL_VOLTAGE"]

            if rated_voltage["exact"]!='':
                rated_voltage=rated_voltage["exact"]
            elif rated_voltage["min"]!='':
                rated_voltage=rated_voltage["min"]
            else:
                rated_voltage=rated_voltage["max"]

            print("rated_c:",rated_capacity)
            print("rated_v:",rated_voltage)
                
            volume=0
            if cell["HAS_FORM_FACTOR"]["value"] == "LiFePO4 (Cylindrical)":
                diameter = self.safe_float(cell["HAS_DIMENSION"]["diameter"])
                print(cell["HAS_DIMENSION"]["length"])
                length = self.safe_float(cell["HAS_DIMENSION"]["height"])
                radius = diameter / 2
                print(diameter)
                print(length)
                print(radius)
                volume = math.pi * (radius ** 2) * length
                print(volume)
                
                N_p=math.ceil(required_capacity/rated_capacity)
                N_s=math.ceil(required_voltage/rated_voltage)

                print("N_p:",N_p)
                print("N_s:",N_s)
                # compute volume of single cell
                
                pack_volume=N_p*N_s*volume

                    # print(cell)
        
                print(pack_volume)
                if pack_volume<=minimum_volume:
                    feasible_packs.append({
                    "cell_data": self.normalize_cell(cell),
                    "series_count": N_s,
                    "parallel_count": N_p,
                    "total_cells": N_s * N_p,
                    "pack_volume": pack_volume
                })  

            elif cell["HAS_FORM_FACTOR"]["value"] == "LiFePO4 (Prismatic)":
                length = self.safe_float(cell["HAS_DIMENSION"]["length"])
                width = self.safe_float(cell["HAS_DIMENSION"]["width"])
                height = self.safe_float(cell["HAS_DIMENSION"]["height"])
                volume = length * width * height 
                        # print(length)
                # print(width)
                # print(height)
                # rated_capacity=int(re.findall(r"\d+", rated_capacity)[0])
                # rated_voltage=int(re.findall(r"\d+", rated_voltage)[0])

                N_p=math.ceil(required_capacity/rated_capacity)
                N_s=math.ceil(required_voltage/rated_voltage)

                print("N_p:",N_p)
                print("N_s:",N_s)
                # compute volume of single cell
                
                pack_volume=N_p*N_s*volume

                    # print(cell)
            
                print(pack_volume)
                if pack_volume<=minimum_volume:
                    feasible_packs.append({
                    "cell_data": self.normalize_cell(cell),
                    "series_count": N_s,
                    "parallel_count": N_p,
                    "total_cells": N_s * N_p,
                    "pack_volume": pack_volume
                })


        return feasible_packs
                


    
    def Reasoner(self,lf_list):

        
        print(lf_list)
        lf_list=lf_list["triplets"]
        conditions = []
        # lf_list_copy=list(lf_list)
        for triplet in lf_list:
            casee=self.check_numerical_triplet(triplet)
            print(casee)
            # casee=json.loads(casee.strip().strip("'"))
            subject=triplet[0]
            relation=triplet[1]
            object=triplet[2]
            
            # print("lf:",lf_list)
            if (relation=="HAS_STANDARD_CHARGING_CURRENT" or 
                relation=="HAS_STANDARD_DISCHARGING_CURRENT" or 
                relation=="HAS_CHARGING_OPERATION_TEMPERATURE" or 
                relation=="HAS_DISCHARGING_OPERATION_TEMPERATURE"):
                # lf_list_copy.remove(triplet)
                print("relation:",relation)
                entity=self.relation_to_entity[relation]
                if casee["case"]==1:
                    
                    value=casee["value"]
                    cypher=f"""MATCH (bp)-[:{relation}]->(d:{entity}) WHERE d.exact = {value} """
                    conditions.append(cypher)

                elif casee["case"]==2 or casee["case"]==3:
                    min_value=casee["min_value"]
                    max_value=casee["max_value"]
                    cypher=f"""MATCH (bp)-[:{relation}]->(d:{entity}) WHERE d.min <= {min_value} AND d.max >= {max_value}"""
                    conditions.append(cypher)

                else:
                    conditions.append(f"c.value = '{object}'")

        # where_clause = " AND ".join(conditions)
        # cypher = f"MATCH (c:Cell) WHERE {where_clause} RETURN c"
        # print(conditions)
        cypher=f"""
        MATCH (bp)
        WHERE EXISTS {{
            {conditions[0]}
        }}
        """
        cypher=f"{cypher}\n"

        for i in range(1,len(conditions)):
            sub_cypher=f"""
        AND EXISTS {{
            {conditions[i]}
        }}"""
            cypher+=sub_cypher
            cypher=f"{cypher}\n"

        cypher+=f"RETURN bp;\n"
        print(cypher)
        # print(lf_list_copy)
        cell_data=self.database.run_query(cypher)
        result=[]
        for cell in cell_data:
            cell_name = cell["bp"]["value"]  # dynamically extract value
            print(cell_name)
            query = f"""
            MATCH (c:Cell)
            WHERE c.value = "{cell_name}"
            MATCH (c)-[r]->(n)
            RETURN 
                c.value AS cell, 
                type(r) AS relation, 
                labels(n) AS node_labels, 
                n AS related_node
            """
            res = self.database.run_query(query)
            result.append(res)

        structured_data=[]

        for cell in result:
            cell_name=cell[0]["cell"]
            data={}
            data["cell"]=cell_name
            for relation in cell:
                data[relation["relation"]]=relation["related_node"]
            structured_data.append(data)
            

        
        return structured_data

    # def get_pack_inputs(self,pack_rq):
    def GenerateText(self, query, memory):

    # Prepare user input (simple and clean)
        user_input = f"""
        USER QUERY:
        {query}

        MEMORY (FEASIBLE PACKS):
        {memory}
        """

        # --- STRICT TEXT-ONLY PROMPT ---
        prompt = """
        You are an AI Battery Pack Designer.

        Your ONLY job in this message is to clearly explain each cell configuration in memory in clean, fluent English with GOOD formatting.

        You may use your engineering knowledge for reasoning,
        BUT:
        - You must NOT invent, modify, or guess ANY numerical values.
        - Every number MUST come directly from memory.
        - If a field is missing, simply omit it — do NOT assume anything.

        INPUT FORMAT:
        Memory contains multiple JSON objects, one per cell configuration.

        You MUST generate a description for EVERY cell in memory.

        ======================
        WHAT TO WRITE (per cell)
        ======================

        Each cell description MUST be beautifully formatted using headings like this:

        **Cell Overview**
        **Configuration**
        **Physical Dimensions**
        **Electrical Output**
        **Volume & Fit**
        **Engineering Trade-offs**

        Content rules:

        1. **Cell Overview**
        - Cell name, chemistry, and form factor (exactly from memory).

        2. **Configuration**
        - N_s, N_p, total cells.
        - Write in sentences, not bullet points if possible.

        3. **Physical Dimensions**
        - Use ONLY values given for height/width/length OR diameter/height.
        - Write full sentences, not raw numbers.

        4. **Electrical Output**
        - Only the final voltage and capacity values (no formulas, no multiplications).

        5. **Volume & Fit**
        - Use pack_volume from memory and comment if the volume looks compact or large.
        - NO invented enclosure dimensions.

        6. **Trade-offs**
        - You may use general engineering knowledge (thermal handling, life cycle, safety, energy density),
            BUT you must NOT create any new numbers or details that are not in memory.

        ======================
        STRICT RULES
        ======================

        - Output MUST be a single assistant text message.
        - NO JSON, NO {}, NO [], NO structured data, NO code, NO formulas.
        - NO tool calls and no mention of tools.
        - NO hallucination or guessing — only memory data + general engineering reasoning.
        - You MUST generate explanations for ALL cells in memory. Never stop after one.


        """

        # --- LLM CALL ---
        response = client.responses.create(
            model=self.model,
            input=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_input},
            ],
            tools=[],   # <-- IMPORTANT: disable tools
        )

        # Extract ONLY text output
        text_output = ""
        for item in response.output:
            if item.type == "message":
                text_output += item.content[0].text

        return text_output


    def Generate(self,query,memory):
        tools = [
            {
                "type": "function",
                "name": "generate_stp_prismatic",
                "description": "Generate CAD .stp file for prismatic battery cell pack",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "series_count": {"type": "integer"},
                        "parallel_count": {"type": "integer"},
                        "height": {"type": "number"},
                        "width": {"type": "number"},
                        "length": {"type": "number"},
                        "cell_name": {"type": "string"}
                    },
                    "required": ["series_count", "parallel_count", "height", "width", "length","cell_name"]
                }
                
            },
            {
                "type": "function",
                "name": "generate_stp_cylindrical",
                "description": "Generate CAD .stp file for cylindrical battery cell pack",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "series_count": {"type": "integer"},
                        "parallel_count": {"type": "integer"},
                        "diameter": {"type": "number"},
                        "height": {"type": "number"},
                        "cell_name": {"type": "string"}
                    },
                    "required": ["series_count", "parallel_count", "diameter", "height","cell_name"]
                }
                
            }
        ]
        prompt = """
        You will output ONLY function_call items.
        No text. No natural language. No explanation.

        For EACH pack in memory:
        - If form_factor == "Prismatic": call generate_stp_prismatic
        - If form_factor == "Cylindrical": call generate_stp_cylindrical

        Arguments must match EXACTLY the fields provided in memory.

        One tool call per pack.
        No text messages.
        """

        print("TOOLS BEING SENT TO API:")
        from pprint import pprint
        pprint(tools)

        user_input=f"This is user question\n{query}\n This is memory\n {memory}\n"
        response=client.responses.create(
            model=self.model,
            input=[
                {"role": "system","content": prompt},
                {"role": "user","content": user_input},
            ],
            tools=tools,
        )
        # response=response.output_text

        return response.output
    
    def GenerateTools(self, memory):
        prompt = """
        You will output ONLY function_call items.
        No text. No natural language. No explanation.

        For EACH pack in memory:
        - If form_factor == "Prismatic": call generate_stp_prismatic
        - If form_factor == "Cylindrical": call generate_stp_cylindrical

        Arguments must match EXACTLY the fields provided in memory.

        One tool call per pack.
        No text messages.
        """
        tools=[
                {
                    "type": "function",
                    "name":"generate_stp_prismatic",
                    "description": "Generate CAD for prismatic pack",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "series_count": {"type": "integer"},
                            "parallel_count": {"type": "integer"},
                            "height": {"type": "number"},
                            "width": {"type": "number"},
                            "length": {"type": "number"},
                            "cell_name": {"type": "string"},
                        },
                        "required": ["series_count","parallel_count","height","width","length","cell_name"]
                    }
                    
                },
                {
                    "type": "function",
                    "name":"generate_stp_cylindrical",
                    "description": "Generate CAD for cylindrical pack",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "series_count": {"type": "integer"},
                            "parallel_count": {"type": "integer"},
                            "diameter": {"type": "number"},
                            "height": {"type": "number"},
                            "cell_name": {"type": "string"},
                        },
                        "required": ["series_count","parallel_count","diameter","height","cell_name"]
                    }
                    
                }
            ]
        response = client.responses.create(
            model=self.model,
            input=[
                {"role": "system","content":  prompt},
                {"role": "user","content": memory},
            ],
            tools=tools
        )

        return response.output

    def ExecuteToolCalls(self, tool_output):
        url_list = []

        for item in tool_output:
            if item.type != "function_call":
                continue

            name = item.name
            print("name:",name)
            args = json.loads(item.arguments)

            # clean file-safe name
            cell_name = args["cell_name"].replace(" ", "").replace(":", "")

            if name == "generate_stp_prismatic":
                cad_path=f"{cell_name}_prismaticpack.step"
                print("args:",args)
                CAD = PrismaticPackCAD(
                    rows=args["series_count"],
                    cols=args["parallel_count"],
                    prism_height=args["height"],
                    prism_width=args["width"],
                    prism_depth=args["length"],
                )
                CAD.generate(cad_path)  
                url_list.append(f"output/{cad_path}")

            elif name == "generate_stp_cylindrical":
                cad_path=f"{cell_name}_cylindricalpack.step"
                print("args:",args)
                CAD = CylindricalPackCAD(
                    rows=args["series_count"],
                    cols=args["parallel_count"],
                    cell_diameter=args["diameter"],
                    cell_height=args["height"],
                )
                print("cad_path:",cad_path)
                CAD.generate(cad_path)
                url_list.append(f"output/{cad_path}")

        return url_list

    def get_answer(self, query):

    # 1. Generate feasible packs
        lf_list, total_requirements = self.LFPlanner(query)
        pack_rq = total_requirements["Pack_Level_Requirements"]
        structured_data = self.Reasoner(lf_list)
        feasible_packs = self.design_battery_pack(structured_data, pack_rq)

        print("Feasible Packs:",feasible_packs)
        serialized_memory = "\n".join([
            json.dumps(pack, ensure_ascii=False) for pack in feasible_packs
        ])
        # 2. Call LLM → TEXT ONLY
        text_output = self.GenerateText(query, serialized_memory)
        print("Text:",text_output)
        # 3. Call LLM → TOOL CALLS ONLY
        tool_output = self.Generate(query,feasible_packs)
        print("Tool:",tool_output)
        # 4. Execute generated tool calls
        url_list = self.ExecuteToolCalls(tool_output)

        return text_output, url_list


    # def get_answer(self,query):

    #     memory=[]
    #     lf_list,total_requirements=self.LFPlanner(query)
    #     pack_rq=total_requirements["Pack_Level_Requirements"]
    #     structured_data=self.Reasoner(lf_list)
    #     # return structured_data,pack_rq
    #     feasible_packs=self.design_battery_pack(structured_data,pack_rq)
    #     # print("lf_list",feasible_packs)
    #     llm_response= self.Generate(query,feasible_packs)

    #     outputs = llm_response.output
    #     text_output =""
    #     tool_calls = []
    #     url_list=[]

    #     for item in outputs:
    #         if item.type == "message":
    #             # this is your main text answer
    #             text_output = item.content[0].text

    #         elif item.type == "function_call":
    #             tool_calls.append({
    #                 "name": item.name,
    #                 "args": json.loads(item.arguments),
    #                 "call_id": item.call_id
    #             })
        
    #     for tc in tool_calls:
    #         name = tc["name"]
    #         args = tc["args"]
            
    #         if name == "generate_stp_prismatic":
    #             series_count=args["series_count"]
    #             parallel_count=args["parallel_count"]
    #             height=args["height"]
    #             width=args["width"]
    #             length=args["length"]
    #             cell_name=args["cell_name"]
    #             cell_name=cell_name.replace(" ","")
    #             print("args:",series_count,parallel_count,height,width,length,cell_name)
    #             CAD=PrismaticPackCAD(rows=series_count,cols=parallel_count,prism_height=height,prism_width=width,prism_depth=length)
    #             CAD.generate(f"{cell_name}_prismaticpack.step")
    #             url_list.append(f"D:\Desktop\Projects\Chatbot\BackEnd\output\{cell_name}_prismaticpack.step")
                
    #         elif name == "generate_stp_cylindrical":
    #             series_count=args["series_count"]
    #             parallel_count=args["parallel_count"]
    #             diameter=args["diameter"]
    #             height=args["height"]
    #             cell_name=args["cell_name"]
    #             cell_name=cell_name.replace(" ","")
    #             print("args:",series_count,parallel_count,height,diameter,cell_name)
    #             CAD=CylindricalPackCAD(rows=series_count,cols=parallel_count,cell_diameter=diameter,cell_height=height)

    #             CAD.generate(f"{cell_name}_cylindricalpack.step")
    #             url_list.append(f"D:\Desktop\Projects\Chatbot\BackEnd\output\{cell_name}_cylindricalpack.step")



    #     # print("text_output:",text_output)
    #     print("tool_calls:",tool_calls)
    #     return text_output,url_list
        

        

        
        

        
def answer_query(query):
    model="gpt-4o-mini"
    llm="gpt"
    folder_path="D:\Desktop\Projects\Chatbot\BackEnd\Database"
    credentials_path="D:\Desktop\Projects\BMS\Credentials\Latest.txt"


    Solver=BatteryPack(
        llm=llm,
        model=model,
        folder_path=folder_path,
        credentials_path=credentials_path,
    )

    return Solver.get_answer(query)

# inputt=input("Enter query")
# print(answer_query(inputt))