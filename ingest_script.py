import os
import shutil
from dotenv import load_dotenv
from git import Repo
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from pymilvus import MilvusClient

load_dotenv()

REPO_URL = "https://github.com/xKrishnaSaxena/Flux"  # Replace with the repo you want to index
TEMP_DIR = "./temp_repo"
MILVUS_URI = os.getenv("MILVUS_URI")
MILVUS_TOKEN = os.getenv("MILVUS_TOKEN")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

def ingest_repo():
    print(f"Starting ingestion for: {REPO_URL}")

    if os.path.exists(TEMP_DIR):
        shutil.rmtree(TEMP_DIR) 
    Repo.clone_from(REPO_URL, TEMP_DIR)
    print("Repo cloned")

    loader = DirectoryLoader(TEMP_DIR, glob="**/*.md", loader_cls=TextLoader, show_progress=True)
    docs = loader.load()
    print(f"Loaded {len(docs)} documents")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        add_start_index=True
    )
    splits = splitter.split_documents(docs)
    print(f"Created {len(splits)} chunAI Reks")

    embeddings = GoogleGenerativeAIEmbeddings(
        model="models/text-embedding-004",
        google_api_key=GOOGLE_API_KEY
    )
    client = MilvusClient(uri=MILVUS_URI, token=MILVUS_TOKEN)
    collection_name = "repo_docs"

    if collection_name not in client.list_collections():
        client.create_collection(
            collection_name=collection_name,
            dimension=768,  
            metric_type="COSINE",
            auto_id=True
        )

    data = []
    for split in splits:
        vector = embeddings.embed_query(split.page_content)
        data.append({
            "vector": vector,
            "text": split.page_content,
            "source": split.metadata.get("source", "unknown")
        })

    client.insert(collection_name=collection_name, data=data)
    print("Vectors stored in Milvus!")

    shutil.rmtree(TEMP_DIR)
    print("Cleanup done.")

if __name__ == "__main__":
    ingest_repo()