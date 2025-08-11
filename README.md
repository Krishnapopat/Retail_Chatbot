# Retail Assistant Chatbot

A sophisticated retail chatbot system built with FastAPI, Streamlit, and Mistral AI that provides intelligent product recommendations and answers customer queries.

## 🌟 Features

- Natural language understanding for product queries
- Smart intent classification
- Product recommendations
- Price inquiries and comparisons
- Real-time chat interface
- Conversation memory
- Query caching for improved performance
- Rate limiting and error handling
- Responsive UI with Streamlit

## 🔧 Technologies Used

- Backend:
  - FastAPI
  - SQLite
  - Mistral AI API
  - Pydantic
  - cachetools
- Frontend:
  - Streamlit
  - Custom CSS styling

## 📋 Prerequisites

- Python 3.8+
- Mistral AI API key
- SQLite database with retail products
- Required Python packages (see requirements.txt)

## 💻 Usage

1. Start the backend server:
```bash
uvicorn main:app --reload
```

2. Launch the Streamlit frontend:
```bash
streamlit run frontend.py
```

3. Open your browser and navigate to:
```
http://localhost:8501
```

## 🗄️ Database Schema

The products table should contain the following columns:
- Product_Name
- Category
- Subcategory
- Brand
- Price
- Supplier_Location
- Material
- Rating_1_Star through Rating_5_Star
- Image_URL

## 🔑 API Endpoints

- POST `/chat/`
  - Accepts JSON with a "query" field
  - Returns JSON with a "response" field

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## 👥 Authors

- Krishna Popat 

## 🙏 Acknowledgments

- Mistral AI for their powerful language model
- Streamlit team for the amazing UI framework
- FastAPI team for the efficient backend framework