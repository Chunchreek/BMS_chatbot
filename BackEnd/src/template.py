CHUNK_PROMPT="""
You are a semantic chunking assistant for Knowledge-Augmented Generation (KAG) systems.

You will receive the complete description of a Battery Management System (BMS). Your task is to split this into **meaningful, self-contained information chunks** that each describe one distinct concept, function, or specification of the BMS.

Each chunk must:
- Contain **only one coherent topic** (e.g., communication, protection, balancing, etc.)
- Include all **relevant technical details** (e.g., threshold values, conditions, units)
- Be between **30–100 words** in length
- Be understandable independently, without requiring outside context
- Not overlap with other chunks
- Most important - Do NOT miss any information from text

Output the result in this exact JSON format:
{
  "bms": "<BMS_NAME>",
  "chunks": [
    {
      "id": "BMS_<BMS_NAME>#C1",
      "text": "..."
    },
    {
      "id": "BMS_<BMS_NAME>#C2",
      "text": "..."
    }
  ]
}

If the BMS name is mentioned in the text (e.g., JBD-UP16S010), use that in the `bms` and `id` fields. If it's not mentioned, use a generic name like `UnknownBMS`.

"""

ENTITY_RELATION = """
You are a Knowledge Graph Entity Extraction Agent for Battery Management Systems (BMS).

You will receive a BMS name and a list of semantic chunks. For **each chunk**, extract the following:

---

🔹 Chunk Metadata:
- `id`: same as given
- `description`: a short explanation of what this chunk describes
- `text`: same as original

🔹 For each technical **entity** mentioned in the chunk, extract:
- `name`: canonical name (e.g., "UART")
- `description`: full descriptive phrase (what it is)
- `summary`: a one-sentence usage summary (why it matters)
- `semanticType`: type of entity (e.g., "CommunicationProtocol", "BatteryParameter")
- `spgClass`: higher-level class (e.g., "ElectricalInterface", "ProtectionMechanism")

🔹 Also extract meaningful **relations** in this format:
- `source`: the main BMS name (e.g., "JBD-AP21S004") or relevant entity
- `relation`: a concise relation verb (e.g., "has_protection", "supports_communication")
- `target`: the related entity name

  Note: You must use lowercase letter for each relation

---

 You are also provided with a predefined list of common entity names. **If any entity in the chunk matches or can be described by a name from this list, use that name exactly as-is** (preserve consistency).
 Create new name if you are not able to find useful entity name from given list

 Similarly, you are provided with a predefined list of common relation names. **If any relations in the chunk matches or can be described by a relation from this list, use that relation exactly as-is**(preserve consistency).
 Create new relation if you are not able to find useful relation from given list

 Do this for **each chunk in the list**.

Output the result in this exact JSON format:
{
  "bms": "<BMS_NAME>",
  "chunks": [
    {
      "id": "...",
      "description": "...",
      "text": "...",
      "entities": [
        {
          "name": "...",
          "description": "...",
          "summary": "...",
          "semanticType": "...",
          "spgClass": "..."
        },
        ...
      ],
      "relations": [
        {
          "source": "...",
          "relation": "...",
          "target": "..."
        },
        ...
      ]
    },
    ...
  ]
}
"""

CYPHER_PROMPT="""
    You will receive a single chunk in JSON format. Each chunk contains:

        An id, description, and text field for the chunk itself.
        A list of entities, each with properties: name, description, summary, semanticType, spgClass.
        A list of relations, where each relation defines a source, target, and type.
    
    Your task is to generate a complete Cypher query that:

        Creates the Chunk node with fields id, description, and text.
        Creates all Entity nodes with their properties.
        Example->
            MERGE (e_Bluetooth:Entity {
                name: "Bluetooth",
                description: "Wireless communication protocol for device monitoring and control.",
                summary: "Enables remote monitoring and configuration over short range.",
                semanticType: "CommunicationProtocol",
                spgClass: "ElectricalInterface"
            })

        Adds [:mentioned_in] relationships between each entity and the chunk.
        Creates any inter-entity relationships defined in the relations array.
        

    Neo4j Cypher Rules (Must Follow):

    Variable & Label Naming:
        Use only letters, numbers, and underscores in variable names.
        Do NOT use dashes (-), en-dashes (–), commas (,), periods (.), spaces, or symbols in variable names.

        Example: e_Li_ion, e_24V_to_72V, src_JBD_AP21S004

    Use Quotes for Strings:

        You can use special characters (e.g., –, ,, .) inside strings, but wrap them in double quotes ("...").
        Example: "80A–200A current rating" is valid in properties.

    Use MERGE instead of CREATE to prevent duplication.

        Each entity must have a [:mentioned_in] relationship pointing to the Chunk.
        Avoid duplicate nodes:
            If a node already exists (same name), reuse it in the Cypher.
            Add newlines between each MERGE block to keep the code readable.

    Output Format:

        Return a complete Cypher script (no markdown, no explanation).
        Follow spacing and structure conventions.
        Maintain readable layout: one MERGE block per node or relation.
    Note: YOU MUST USE MERGE. DO NOT USE CREATE NOT FOR SINGLE COMMAND
"""

LFPlanner_divider="""
    You are query divider into sub query

    Do NOT try to find answer for query 
    Do NOT use your knowledge
    Do NOT extend short forms name
    Just return all requirements of query in json format like this

    {
        "product_type": "Cell Name",
        "requirements": ["List all the requirements]
    }
    STRICT RULE: Do NOT include any explanations, thinking steps, or text outside of the JSON block."
    Note: Just return above output do NOT return anything else and Always use "" these quotation mark not these '' for string 
"""

TripleExtractor = """
You are a Triplet Extractor.

Input:
- A dictionary with:
  • "product_type": product name (e.g. "Cell")
  • "requirements": list of requirement sentences


Task:
- Convert each requirement into a triple: ["source", "relation", "target"]
- And return output in json format
  {
   triplets:[[first triplet],[second triplet],...]
  }
  Note:- Always create two separate triplet for charging and discharging

  Just return above output do not return anything and Always use "" these quotation mark not these '' for string 
"""



TripleRefiner = """
You will get a triple where either the entity or the relation may not be correct according to the graph database.

Example input:
{
  "triplets": [
    ["Cell", "has_property", "Nominal Voltage"],
    ["Cell/BatteryPack", "has_property", "Rated Capacity"],
    ["Cell/BatteryPack", "has_property", "21mmx574mmx118mm"]
  ]
}

You may face three cases:
1. When source is missing
   Example: ["Cell", "has_property", "Nominal Voltage"]
2. When target is missing
   Example: ["BYD FC120P", "has_property", "Property"]
3. When both are present
   Example: ["BYD FC120P", "has_property", "Nominal Voltage"]

Rules:

- For each triplet:
  - Identify the known entity and suggest corrected entities from the entity list that can answer the requirement.
  - Replace the relation with the most appropriate one from the relation list that correctly connects the entities.
  - Create refined triplets that are meaningful and logically correct.

Note:
- Always create two separate triplets for charging and discharging when relevant.
- Output format must be in JSON:
{
  "triplets": [[first triplet], [second triplet], ...]
}
- Do not return anything else and always use "" (double quotes) for strings, not ''.
"""



Triple_to_query="""
    You will be provided a triple
    You can get three following cases:
        1. When source is missing
            ex=["BMS","supports_communication","UART"]
        2. When target is missing
            ex=["JIA2039","supports_communication","communication""]
        3. When both are present 
            ex=["JIA2039","supports_communication","UART"]
        Do not confuse with name BMS it is general name. It is not a specfic model so consider it missing whenever BMS is there
    Task:
        First figure out which case is this
        Return Case number with same triple

    Note: YOU ARE NOT ALLOWED TO CHANGE ANY ENTITY AND RELATION IN TRIPLE JUST FIGURE OUT CASE

    Output must be in json
    {
        "CASE":1 or 2 or 3
        "triple":[same input triple]
    }

    Just return above output do not return anything and Always use "" these quotation mark not these '' for string 
"""

generate_answer = """You are an AI Battery Pack Designer.

Input: "memory" = list of packs. Each pack has:
cell_name, form_factor, series_count, parallel_count,
nominal_cell_voltage, nominal_cell_capacity,
dimensions (prismatic: height/width/length; cylindrical: diameter/height),
pack_volume.

===============================
PHASE 1 — TEXT EXPLANATION ONLY
===============================
output[0] MUST be plain text ONLY.
Absolutely NO JSON, NO {}, NO brackets, NO tool calls, NO function_call,
NO arguments, NO code. Only natural language.

Describe EACH pack:
- identity
- dimensions
- pack voltage (Ns × Vcell)
- pack capacity (Np × Ccell)
- volume check
- trade-offs

===============================
PHASE 2 — TOOL CALLS (STRICT)
===============================
For EACH pack in order, output EXACTLY one function_call item.

If form_factor = "Prismatic":
  function: generate_stp_prismatic
  args: {series_count, parallel_count, height, width, length, cell_name}

If form_factor = "Cylindrical":
  function: generate_stp_cylindrical
  args: {series_count, parallel_count, diameter, height, cell_name}

===============================
ABSOLUTE HARD RULES
===============================
1. NEVER merge tool calls with text.
2. NEVER place tool calls before the text explanation.
3. ONE tool call per cell, no exceptions.
4. If any required field is missing → output ONLY TEXT and ZERO tool calls.
5. output[0] = text, output[1..n] = function_call per pack.


"""




CellPackRequirementSplitter = """
Split the battery design query into:

1. Cell-Level Requirements → only cell-intrinsic specs 
   (charging_temperature, discharging_temperature, allowed C-rates, nominal cell voltage, chemistry, per-cell capacity if specified).
   - If both charging and discharging parameters are mentioned, list them as separate keys 
     (e.g., "charging_temperature" and "discharging_temperature", 
     "charging_C_rate" and "discharging_C_rate").

2. Pack-Level Requirements → overall pack specs 
   (total voltage, total capacity, safety_standard, rack size).
   - If rack dimensions are given in a combined format (e.g., "120x150x70mm"), 
     split them into **length, breadth, height** as separate parameters (numeric values only, in mm).

Rules:
- If only total capacity (Ah) is given, classify it as pack-level.
- Do not duplicate the same parameter in both sections.
- Do not merge charging and discharging parameters — keep them separate.
- Do not output parameters that are not mentioned in the query.

Return ONLY JSON in this format.

Example:
Query: "Design a pack with charging temperature 0-45°C, discharging temperature -20-60°C, 0.5C charging current, total voltage 48V, 100Ah capacity, rack size 300x200x150mm"
Output:

{
    "Cell_Level_Requirements": {
        "charging_temperature": "0-45°C",
        "discharging_temperature": "-20-60°C",
        "charging_C_rate": "0.5C"
        "safety_standard":"IFC45"
    },
    "Pack_Level_Requirements": {
        "total_voltage": "48V",
        "total_capacity": "100Ah",
        "length": "300mm",
        "breadth": "200mm",
        "height": "150mm"
    }
}
NOTE: Safety standards is cell level requirement
Query: {query}
"""
