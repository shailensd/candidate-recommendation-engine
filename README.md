# 🧠 Candidate Recommendation Engine

Ranks candidate resumes against a job description and suggests interview questions for the top candidates.

## 📋 Project Requirements

This application was built to meet the following requirements:
- ✅ Accept a **job description** (text input)
- ✅ Accept a **list of candidate resumes** (via file upload or text input)
- ✅ Generate **embeddings** (using Sentence Transformers)
- ✅ Compute **cosine similarity** between job and each resume
- ✅ Display the **top 5-10 most relevant candidates** with:
  - Name/ID and similarity score
  - **BONUS**: AI-suggested interview questions for each candidate

**Technology Stack**: Streamlit, Python, Sentence Transformers, Google Gemini API

## 🎯 Overview

This application helps recruiters and hiring managers quickly identify the best candidates for job openings by:
- Analyzing job descriptions and candidate resumes
- Computing semantic similarity using embeddings
- Suggesting interview questions, including for recruiters new to the field
- Detecting and handling duplicate candidates automatically

## ✨ Features

### Core Functionality
- ✅ **Job Description Input** - Text area for entering job requirements
- ✅ **Resume Upload** - Support for PDF and DOCX files
- ✅ **Manual Resume Entry** - Text input for resume content
- ✅ **Embedding Generation** - Using Sentence Transformers
- ✅ **Cosine Similarity** - Semantic matching between job and resumes
- ✅ **Top 5-10 Candidates** - Ranked by relevance score
- ✅ **Interview Questions** - Built around gaps between the job and the resume, in plain-language or technical mode, with what a good answer and warning signs sound like

### Advanced Features
- 🔍 **Duplicate Detection** - Identifies and removes duplicate candidates
- 📥 **CSV Export** - Download results for further analysis
- 🔐 **User Authentication** - Simple login system
- 🎨 **Modern UI** - Clean, responsive Streamlit interface

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Google Gemini API key (only for interview questions; ranking works without it)

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/shailensd/candidate-recommendation-engine.git
   cd candidate_recommendation_engine
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**
   ```bash
   # Create .env file
   echo "GEMINI_API_KEY=your_api_key_here" > .env
   ```

5. **Run the application**
   ```bash
   streamlit run app.py
   ```

### React frontend (in progress)

The same features with a React interface on a FastAPI backend. It needs Node 22.12 or newer. Run each command in its own terminal from the project folder:

```bash
uvicorn api.main:get_app --factory --port 8000
```

```bash
cd frontend && npm install && npm run dev
```

Then open http://localhost:5173.

### Usage

1. **Login or Sign up**
   - You can create a user via the **Sign up** tab in the app, or use the seeded demo account:
     - `demo` / `Demo@123`
2. **Enter Job Description** in the text area
3. **Upload Resumes** (PDF/DOCX) or enter manually
4. **Click "Recommend Candidates"** to analyze
5. **View Results** and generate interview questions for a candidate
6. **Download CSV** for further analysis

## 🏗️ Architecture

### Modular Design
```
candidate_recommendation_engine/
├── app.py                 # Main Streamlit application
├── engine/               # Core processing engine
│   ├── parser.py         # Resume text extraction & parsing
│   ├── recommender.py    # Main recommendation logic
│   ├── similarity.py     # Embedding & similarity calculation
│   └── questions.py      # Interview question generation
├── ml_utils/             # Machine learning utilities
│   └── embedding_model.py # Sentence transformer model
├── test_engine.py        # Comprehensive test suite
├── test_data.py          # Sample data for testing
└── run_tests.py          # User-friendly test runner
```

### Key Components

#### 1. **Parser (`engine/parser.py`)**
- Extracts text from PDF and DOCX files
- Parses candidate information (name, email, phone)
- Supports international phone formats

#### 2. **Recommender (`engine/recommender.py`)**
- Orchestrates the entire recommendation process
- Detects and removes duplicate candidates
- Generates embeddings and computes similarity
- Ranks candidates by relevance score

#### 3. **Similarity (`engine/similarity.py`)**
- Uses Sentence Transformers for embedding generation
- Computes cosine similarity between job and resumes

#### 4. **Questions (`engine/questions.py`)**
- Suggests 5 interview questions per candidate with Google Gemini 2.5 Flash
- Plain-language and technical modes
- Explains why to ask, what a good answer sounds like and the warning signs

## 🔧 Technical Details

### Technologies Used
- **Frontend**: Streamlit (Python web framework)
- **NLP**: Sentence Transformers (all-MiniLM-L6-v2)
- **Interview Questions**: Google Gemini 2.5 Flash API
- **File Processing**: pdfplumber, python-docx
- **Data Processing**: Pandas, NumPy, Scikit-learn
- **Auth + DB**: SQLite + SQLAlchemy + Passlib (PBKDF2-SHA256)

### Algorithm
1. **Text Extraction**: Parse resumes from PDF/DOCX files
2. **Information Extraction**: Extract name, email, phone
3. **Duplicate Detection**: Remove duplicate candidates
4. **Embedding Generation**: Convert text to vectors, splitting long resumes into overlapping chunks
5. **Similarity Calculation**: Average cosine similarity across a resume's chunks, and BM25 keyword match
6. **Ranking**: Fuse the two rankings (see [evaluation](evaluation/README.md))
7. **Interview Questions**: Generated on request for a chosen candidate

### Ranking quality

Measured with the [evaluation harness](evaluation/README.md) on 30 resumes. P@5 is the share of the top 5 that are a fit; NDCG@10 rewards putting the strongest candidates highest (1.0 is ideal).

| Method | P@5, 3 development jobs | NDCG@10, development | P@5, 2 test jobs | NDCG@10, test |
|---|---|---|---|---|
| One embedding per resume (earlier version) | 0.60 | 0.83 | 0.60 | 0.94 |
| Keyword matching only (BM25) | 0.80 | 0.89 | 0.60 | 0.99 |
| **Hybrid (current)** | **0.87** | **0.92** | **0.70** | **0.97** |

This is a small benchmark: the data is synthetic and AI-written, and the labels have not had an independent human review. Treat the numbers as indicative.

## 🧪 Testing

### Run Tests
```bash
# Quick test (basic functionality)
python run_tests.py

# Comprehensive test suite
python test_engine.py
```

### Test Coverage
- ✅ Import validation
- ✅ Text processing and cleaning
- ✅ Embedding generation
- ✅ Similarity calculation
- ✅ Duplicate detection
- ✅ Error handling
- ✅ Full pipeline testing

## 📊 Sample Results

The application provides:
- **Ranked candidate list** with similarity scores
- **Interview questions** for the top candidates, on request
- **Duplicate detection** warnings
- **CSV export** for further analysis

## 🔒 Security & Privacy

- **Local Ranking**: Parsing and ranking run locally
- **Gemini**: Generating questions sends the job description and that resume to Google, with email addresses and phone numbers removed
- **Storage**: Resumes are not saved; the local database holds user accounts
- **API Key**: Read from `.env`, which is not committed


## 📝 License

This project is licensed under the MIT License.

## 🆘 Support

For issues and questions:
1. Check the test suite: `python run_tests.py`
2. Review the logs for error messages
3. Ensure all dependencies are installed
4. Verify your Gemini API key is set correctly

## 🎯 Future Enhancements

- [ ] Add appointment scheduler
- [ ] Improve UI with other libraries/frameworks
- [ ] Provide advanced analytics
- [ ] Multi-language support
- [ ] Advanced filtering options
- [ ] Integration with ATS systems
- [ ] Batch processing for large datasets
- [ ] Custom embedding models
- [ ] Real-time collaboration features


