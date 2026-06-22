# ERP Business Co-Pilot (Voice-First)

## Project Goal

Build a multilingual voice-based AI business assistant that can understand Hindi, English, Gujarati, Hinglish, and mixed-language queries and answer business-related questions using ERP-style data.

The assistant should behave like a business analyst rather than a traditional chatbot.

Users should be able to speak naturally and receive accurate business insights through voice responses.

---

# Core Objectives

The system should:

* Understand spoken queries
* Handle Hindi, English, Gujarati, and mixed language conversations
* Query structured business data
* Maintain conversational context
* Generate business insights
* Provide analytical summaries
* Work primarily on free-tier services and open-source tools
* Achieve measurable performance metrics

---

# Supported Business Domains

## Inventory

Examples:

* Current stock
* Product availability
* Stock comparison

Example Queries:

* Polycab ka stock kitna hai?
* Finolex inventory check karo.
* Sabse zyada stock kis product ka hai?

---

## Sales

Examples:

* Monthly sales
* Product performance
* Revenue analysis

Example Queries:

* Last month sales kitni hui?
* June ki sales bata.
* Sabse zyada revenue kis product ne generate kiya?

---

## Customers

Examples:

* Customer lookup
* Customer ranking
* Purchase history

Example Queries:

* Top 5 customers bata.
* Surat ke customers bata.
* ABC Electricals ne kitna maal liya?

---

## Purchases

Examples:

* Supplier analysis
* Purchase trends

Example Queries:

* Is month kitna purchase hua?
* Sabse zyada purchase kis supplier se hua?

---

## Payments

Examples:

* Outstanding payments
* Pending invoices

Example Queries:

* Pending payments bata.
* ABC Electricals ka outstanding amount kitna hai?

---

# Dataset Design

## Sheet 1: Products

Columns:

* Product_ID
* Product_Name
* Brand
* Category
* Size
* Unit
* Purchase_Price
* Selling_Price

---

## Sheet 2: Inventory

Columns:

* Product_ID
* Current_Stock
* Warehouse

---

## Sheet 3: Customers

Columns:

* Customer_ID
* Customer_Name
* City
* Phone
* GST
* Customer_Type

---

## Sheet 4: Sales

Columns:

* Sale_ID
* Date
* Customer_ID
* Product_ID
* Quantity
* Revenue

---

## Sheet 5: Purchases

Columns:

* Purchase_ID
* Date
* Supplier
* Product_ID
* Quantity
* Cost

---

## Sheet 6: Payments

Columns:

* Payment_ID
* Customer_ID
* Invoice_No
* Amount
* Due_Date
* Status

---

# Voice Capabilities

## Speech Recognition

Target:

WER < 5%

Features:

* Hindi support
* English support
* Gujarati support
* Hinglish support
* Mixed language support

---

## Speech Synthesis

Features:

* Natural voice
* Low latency
* Human-like pauses
* Correct pronunciation

Target MOS:

4.5+

---

# Conversation Capabilities

## Context Retention

Example:

User:

Top customer bata.

Bot:

ABC Electricals.

User:

Usne kitna purchase kiya?

Bot should understand:

"Usne" = ABC Electricals

---

## Memory

Conversation memory should remain active throughout the session.

---

## Barge-In

User should be able to interrupt the bot while it is speaking.

Example:

Bot:

Aapki sales—

User:

Ruko.

Bot should stop immediately.

---

# Analytics Capabilities

The assistant should perform:

* Product ranking
* Customer ranking
* Revenue ranking
* Stock analysis
* Purchase analysis
* Payment analysis
* Business health summaries

---

# Business Health Mode

Example:

User:

Business ka status bata.

Bot:

Today's Sales: ₹X

Top Product: Product A

Pending Payments: ₹Y

Highest Customer: Customer B

Overall Health: Good

---

# AI Architecture

Voice Input

↓

Speech-to-Text

↓

Language Detection

↓

Intent Detection

↓

Entity Extraction

↓

Conversation Engine

↓

Business Query Engine

↓

LLM Layer (Groq)

↓

Response Generation

↓

Text-to-Speech

↓

Voice Output

---

# Technology Stack

Frontend

* React

Backend

* FastAPI

Database

* SQLite

Vector Database

* ChromaDB

Speech-to-Text

* Whisper



Memory

* SQLite Session Memory
* ChromaDB Long-Term Memory



LLM

* Groq-hosted models (Primary)

Embeddings

* Sentence Transformers

Text-to-Speech

* Kokoro

---

# Evaluation Metrics

Speech Recognition

* Word Error Rate (WER)

Target:

< 5%

---

Intent Understanding

* Intent Accuracy

Target:

> 95%

---

Entity Extraction

* F1 Score

Target:

> 90%

---

Conversation Quality

* Task Completion Rate

Target:

> 90%

---

Memory

* Context Retention

Target:

> 95%

---

Voice Quality

* MOS

Target:

> 4.5

---

Latency

First Response:

< 500 ms

End-to-End:

< 1.5 sec

---

Multilingual Understanding

Target:

> 95%


---

# Final Outcome

The final system should behave like a business co-pilot that allows users to speak naturally and obtain inventory, sales, customer, purchase, payment, and analytical insights through voice conversation without manually interacting with dashboards, reports, or spreadsheets.
