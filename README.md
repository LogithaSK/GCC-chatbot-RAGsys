# 🏛️ GCC Assist – Public Grievance Redressal Chatbot

### AI-Powered Citizen Assistance Using Retrieval-Augmented Generation (RAG)

GCC Assist is an AI-powered Public Grievance Redressal Chatbot designed to simplify how citizens access Greater Chennai Corporation (GCC) grievance-related information and services.

The system combines **Retrieval-Augmented Generation (RAG), Large Language Models (LLMs), semantic search, and database integration** to provide relevant answers to citizen queries and retrieve existing complaint information.

Rather than relying entirely on predefined responses, GCC Assist retrieves relevant information from a structured knowledge base and uses it to generate contextually relevant answers.

---

## 🚀 Key Features

- **AI-Powered Conversations:** Interactive chatbot for answering civic-related queries.
- **RAG-Based Question Answering:** Retrieves relevant information from a knowledge base before generating responses.
- **Semantic Search:** Uses vector embeddings and ChromaDB to identify relevant FAQs based on meaning rather than exact keyword matching.
- **Complaint Status Retrieval:** Retrieves complaint information directly from the MySQL database.
- **User Authentication:** Supports user authentication and OTP-based verification workflows.
- **Conversation Context:** Maintains conversational context to support follow-up questions.
- **Fallback Handling:** Provides appropriate fallback responses when relevant information is unavailable.
- **Unanswered Query Tracking:** Stores unanswered queries for further analysis and knowledge-base improvement.

---

## 🧠 AI Architecture

GCC Assist implements a Retrieval-Augmented Generation pipeline.

### RAG Workflow

1. **User Query:** The citizen submits a question through the chatbot interface.
2. **Query Processing:** The backend processes and prepares the query for retrieval.
3. **Embedding Generation:** The query is converted into a vector representation.
4. **Semantic Retrieval:** ChromaDB searches for relevant FAQ entries using vector similarity.
5. **Context Preparation:** Retrieved information is passed to the language model.
6. **Response Generation:** The LLM generates a response grounded in the retrieved context.
7. **Response Delivery:** The generated response is returned to the frontend.

### AI Models and Components

| Component | Technology |
|---|---|
| Language Model | Qwen 2.5 (7B) |
| LLM Runtime | Ollama |
| Embedding Model | Nomic Embed Text |
| Vector Database | ChromaDB |
| Retrieval Architecture | Retrieval-Augmented Generation (RAG) |

### Knowledge Base

The system uses a structured FAQ knowledge base containing **167 frequently asked questions** related to public grievance services.

The retrieval system was evaluated using a benchmark dataset of 738 queries, with the following retrieval results:

| Evaluation Metric | Result |
|---|---:|
| Recall@1 | 1.00 |
| Recall@3 | 1.00 |
| Recall@5 | 1.00 |

*These are retrieval evaluation results, not end-to-end answer accuracy measurements.*

---

## 🏗️ System Architecture

```text
             CITIZEN
                |
                v
       REACT FRONTEND
                |
                v
         FASTAPI BACKEND
                |
        +-------+-------+
        |               |
        v               v
   RAG PIPELINE     MYSQL DATABASE
        |               |
        v               v
    EMBEDDINGS      USER RECORDS
        |           COMPLAINTS
        v
     CHROMADB
        |
        v
   SEMANTIC SEARCH
        |
        v
   RETRIEVED CONTEXT
        |
        v
    OLLAMA + QWEN
        |
        v
   GENERATED ANSWER
        |
        v
    CHAT INTERFACE
```

---

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Frontend | React.js, JavaScript, HTML, CSS |
| Backend | Python, FastAPI |
| Database | MySQL |
| AI Architecture | Retrieval-Augmented Generation |
| Language Model | Qwen 2.5 (7B) |
| Model Runtime | Ollama |
| Embeddings | Nomic Embed Text |
| Vector Database | ChromaDB |
| Version Control | Git, GitHub |

---

## ⚙️ Installation and Setup

### Prerequisites

Install the following before running the project:

- Python 3.11+
- Node.js and npm
- MySQL Server
- Ollama
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/LogithaSK/GCC-chatbot-RAGsys.git
```

```bash
cd GCC-chatbot-RAGsys
```

### 2. Configure Environment Variables

Create the required `.env` file using the environment configuration template.

Configure the necessary database credentials, application settings, and model configuration.

**Important:** Never upload your `.env` file or expose database credentials, passwords, or secret keys in a public repository.

### 3. Install Ollama Models

Install and start Ollama.

Pull the required models:

```bash
ollama pull qwen2.5:7b
```

```bash
ollama pull nomic-embed-text
```

Ensure the Ollama service is running locally.

### 4. Install Backend Dependencies

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```bash
.venv\Scripts\activate
```

Install the dependencies:

```bash
pip install -r requirements.txt
```

Return to the project root after installation.

### 5. Install Frontend Dependencies

Navigate to the frontend directory:

```bash
cd frontend
```

Install the required packages:

```bash
npm install
```

### 6. Run the Application

From the project root, execute:

**Windows:**

```bash
start.bat
```

Start the frontend separately if it is not included in the startup script.

Refer to the frontend configuration for its development server command.

---

## 🗄️ Database Integration

MySQL is used to manage structured application data, including:

- User information and authentication records.
- Complaint details and complaint status.
- Session-related information.
- Unanswered query records.

The chatbot distinguishes between general information queries and complaint-related queries, allowing complaint information to be retrieved from the database instead of relying on generated answers.

---

## 🎯 Project Objectives

1. Simplify access to public grievance information.
2. Reduce the effort required to find relevant civic-service information.
3. Implement context-aware AI responses using RAG.
4. Enable database-driven complaint information retrieval.
5. Demonstrate the practical application of Generative AI in public service systems.

---

## 🔮 Future Enhancements

- Multilingual support for regional languages.
- Integration with official GCC grievance management services.
- Real-time complaint notifications.
- Improved retrieval and response evaluation.
- Deployment on a scalable cloud infrastructure.


## 📄 License

This project is developed for educational and demonstration purposes.

---

⭐ If you find this project interesting, consider giving the repository a star!