| UNIVERSITY OF GREENWICH / COMP-1682-M02-2023-24 / Final Year Projects / Project Proposal |
|---|

| Student name | To Thanh Tri |
|---|---|
| ID number (00xxxxxxx) | 001340285 |
| Lecturer/Tutor name | Ma Truong Thanh |
| Student submission date | 29 November 2026 |

List of Tables

Table 1: Provisional success targets	5

Table 2: Functional scope of the system (use cases UC1–UC15)	7

Table 3: AI functions and their priority	9

Table 4: Comparison of similar products with the proposed system	15

Table 5: Proposed technology stack	24

Table 6: Project schedule (working days)	33

Table 7: Risk register	44

Table 8: Evaluation plan for the AI modules	46

List of Figures

Figure 1: Use case overview of the Job Recommendation System	7

Figure 2: Conceptual AI pipeline of the proposed system	21

Figure 3: High-Level System Architecture of the Job Recommendation System	24

Figure 4: Gantt chart — Initiation phase	42

Figure 5: Gantt chart — Planning phase	42

Figure 6: Gantt chart — Research and analysis phase	43

Figure 7: Gantt chart — Design phase	43

Figure 8: Gantt chart — Execution phase	43

Figure 9: Gantt chart — Testing and evaluation phase	44

Figure 10: Gantt chart — Closing phase	44

COMP 1682.1 Project Proposal
“Job Recommendation System: An Explainable, AI-Driven Platform for Matching Job Seekers with Employment Opportunities” 
To Thanh Tri
BSc (Hons) Computing
001340285

# 1. Overview

Online recruitment platforms connect job seekers and employers. However, the growing volume of vacancies intensifies information overload, while keyword searches may retrieve poorly matched opportunities and require candidates to re-enter information from their curricula vitae (CVs). Limited recommendation transparency can weaken trust (Tintarev and Masthoff, 2015), while sparse interaction data exacerbate the cold-start problem (de Ruijt and Bhulai, 2021). Data protection and algorithmic bias also complicate automated recruitment (Raghavan et al., 2020). This project proposes a web-based, AI-powered Job Recommendation System that combines natural language processing (NLP) and hybrid recommendation techniques to deliver personalised, explainable job matching. It will extract candidates’ education, skills and experience from uploaded CVs to generate structured profiles for user verification. Sentence embeddings and cosine similarity will measure semantic alignment between profiles and job descriptions; content-based filtering and collaborative signals will be incorporated when sufficient behavioural data are available. Weighted scores and explanations will improve recommendation interpretability. The platform will use FastAPI, PostgreSQL and pgvector, following Scrum. Alongside the three core AI modules, AI 4 (similar-job suggestions), AI 5 (skill-gap analysis) and AI 6 (candidate suggestions) are committed extension prototypes. AI 7 (AI-assisted job-description generation), AI 8 (feedback sentiment analysis) and AI 9 (fraudulent vacancy detection) are best-effort prototypes, subject to time and project priorities. Recommendation performance will be benchmarked against four alternatives: TF-IDF, BM25, a pre-trained multilingual embedding model, and a BM25–embedding reciprocal-rank fusion. CV extraction accuracy will be assessed against manually annotated ground truth using a locked test set of real CVs. The system aims to help job seekers find relevant opportunities, improve employer screening, and help administrators identify potentially fraudulent vacancies. Ultimately, the project seeks to reduce information asymmetry and demonstrate explainable AI in a bilingual Vietnamese–English recruitment context.

Keywords: Job Recommendation System, Hybrid Recommender System, Content-Based Filtering, Collaborative Filtering, Natural Language Processing (NLP), Named Entity Recognition (NER), CV Parsing, BM25, Sentence Embeddings, Cosine Similarity, Explainable AI (XAI), FastAPI, PostgreSQL, pgvector.

# 2. Aim

The aim of this project is to design, implement and evaluate a web-based, AI-powered Job Recommendation System that facilitates personalised and explainable matching between job seekers and employers.

Upon completion, the project will deliver a functional web application implementing fifteen use cases (UC1–UC15) for job seekers, employers, administrators and the email system. The platform will incorporate three core AI modules: automated CV analysis (AI 1), hybrid job recommendation (AI 2) and explainable match scoring (AI 3). These modules will enable automatic CV information extraction, ranked job recommendations based on candidate suitability, and transparent explanations of matching results. Three extension prototypes, namely similar-job suggestion (AI 4), skill-gap analysis (AI 5) and candidate suggestion (AI 6), are committed in the sprint plan. Three further prototypes, namely feedback sentiment analysis (AI 8), posting content support (AI 7) and spam and fraud detection (AI 9), will be attempted in that order only if time permits.

The project will also produce an evaluation report that compares recommendation performance against four baselines (TF-IDF, BM25, an off-the-shelf multilingual embedding model and a BM25-plus-embedding fusion), assesses usability, and measures CV extraction accuracy on a locked test set of real CVs. Supporting deliverables include the requirements specification, system design models, test report and final project report.

Success will be judged against the following provisional targets.

Table 1: Provisional success targets

| Measure | Provisional target | Evaluated on |
|---|---|---|
| AI 1: CV extraction, entity-level micro-F1 | At least 0.80, with a 95% bootstrap confidence interval | A locked test set of at least 25 real CVs (contingency minimum 15, Section 4.3.2); synthetic and public data are reported separately and never as the headline figure |
| AI 2: NDCG@10 | At least 5% relative improvement over the strongest of the four baselines, and at least 10% over BM25, both with a paired bootstrap 95% confidence interval and effect size (with 20 test queries a significance test has little power, so it is reported but is not the pass criterion). The pass criterion is the point estimate: at least 5% relative improvement over the strongest baseline, and a lower bound above zero for the 95% paired-bootstrap interval of the improvement over BM25. | 20 test queries with independently labelled relevance (Section 4.4); weights tuned only on 10 separate development queries |
| Usability: System Usability Scale (SUS) | Mean of at least 70, reported with a 95% confidence interval | 15-20 participants |
| Explanation quality | Mean clarity rating of at least 4 out of 5 | Same participants |
| Performance | Median response time below 2 s when ranking 10,000 vacancies and generating the explanations, for one user and for 10 concurrent users; 95th percentile and hardware also reported | Hardware fixed in Task 18 |

These targets are provisional. They will be reviewed after the technical spike (Task 18) and the baseline experiments and the development-set labelling (Sprint 6, Task 31), and no later than 18 June 2027. Any revision will be agreed with the supervisor and documented in the final report, together with the justification and the new target values. If the strongest baseline proves hard to beat, the result will be reported honestly, including any negative or neutral finding, together with the benefits of explanation and cold-start handling.

## 2.1. Functional scope

The system supports four actors. The job seeker creates a profile, receives recommendations, and views and saves vacancies. The employer publishes vacancies and provides feedback. The administrator governs users, postings and system configuration. The email system delivers verification messages. Figure 1 summarises the use cases and their relationships, and Table 2 lists each function with its actors and the AI support that it receives.

Figure 1: Use case overview of the Job Recommendation System

Table 2: Functional scope of the system (use cases UC1–UC15)

| Code | Function and description | Actor(s) | AI functionality |
|---|---|---|---|
| UC1 | Register account: creates an account with an email address and password; includes email verification (UC2). | Job Seeker, Employer | – |
| UC2 | Verify email: sends a link or code to activate the account; included by UC1 and UC4. | Email System | – |
| UC3 | Log in: authenticates the user by email and password. | Job Seeker, Employer, Administrator | – |
| UC4 | Forgot password: resets the password through email verification (UC2). | Job Seeker, Employer, Administrator | – |
| UC5 | Log out: terminates the user session. | Job Seeker, Employer, Administrator | – |
| UC6 | Manage job seeker profile: parent function extended by UC11–UC13. | Job Seeker, Administrator | Core: AI 1; Extension: AI 5 |
| UC7 | Recommend jobs: presents a ranked list of suitable vacancies; extended by UC14 and UC15. | Job Seeker | Core: AI 2, AI 3 |
| UC8 | Post job vacancy: creates and publishes a recruitment notice. | Employer | Extension: AI 6, AI 7 |
| UC9 | Administer system: manages users, postings and configuration. | Administrator | Extension: AI 9 |
| UC10 | Send feedback: submits comments and ratings on system quality and recommendations. | Job Seeker, Employer | Extension: AI 8 |
| UC11 | Create profile: enters education, skills, experience and expectations; optional CV upload. | Job Seeker | Core: AI 1 |
| UC12 | Update profile: edits an existing profile. | Job Seeker | Extension: AI 5 |
| UC13 | Delete profile: removes the profile record, the stored CV file, the derived embedding and the associated interaction data. | Job Seeker | – |
| UC14 | View job details: displays the complete notice of a recommended vacancy. | Job Seeker | Extension: AI 4 |
| UC15 | Save job: stores a vacancy for later viewing. | Job Seeker | Extension: AI 4 |

Scope clarification. Several functions referred to elsewhere in this proposal are realised within the fifteen use cases rather than as separate use cases: (i) the employer views the candidates proposed by AI 6 within UC8; (ii) employer verification and the review of postings flagged by AI 9 are performed by the administrator within UC9; (iii) a job seeker's consent to be visible to employers is recorded within UC6 and UC11; (iv) saved vacancies are listed within UC7; and (v) the job seeker may browse vacancies beyond the recommended list within UC7. Online job application, messaging between users, and company-profile pages are out of scope.

## 2.2. AI scope and prioritisation

Nine AI functions are associated with the use cases. Because the project must be completed within a fixed academic timetable, they are divided into a core group (AI 1, AI 2 and AI 3), which is the intellectual and technical heart of the project and will be completed to a high standard, and an extension group (AI 4 to AI 9), which broadens the system. Within the extension group, AI 4, AI 5 and AI 6 are committed prototypes, and AI 8, AI 7 and AI 9 are best-effort prototypes. The numbering follows this grouping: the core modules are numbered first, in the order of their dependencies (CV analysis feeds recommendation, which feeds explanation).

Table 3: AI functions and their priority

| No. | AI function | Use case | Proposed technique | Priority |
|---|---|---|---|---|
| 1 | CV analysis: reads an uploaded CV and pre-fills education, skills and experience for user confirmation. | UC11, UC6 | NLP; named entity recognition (NER); OCR as fallback | Core |
| 2 | Job recommendation: matches profiles (skills, experience, location, expected salary) with vacancies and ranks them by suitability. | UC7 | Content-based filtering, multilingual embeddings, cosine similarity; collaborative signals as an optional hybrid component | Core |
| 3 | Match score and rationale: states the degree of fit (%) and explains it, for example 6 of 7 required skills matched. | UC7 | Explainable AI; weighted score computation | Core |
| 4 | Similar jobs: suggests vacancies with comparable content when one is viewed or saved. | UC14, UC15 | Item-based similarity; embeddings | Extension (committed) |
| 5 | Skill-gap analysis: identifies missing skills relative to the desired job and proposes additions. | UC12, UC6 | Skill-gap analysis; NLP | Extension (committed) |
| 6 | Candidate suggestion: proposes suitable candidates to employers (the reverse of AI 2). | UC8 | Embeddings; similarity ranking | Extension (committed) |
| 7 | Posting content support: helps draft job descriptions and auto-tags skills and industries. | UC8 | Large language model (LLM); text classification | Extension (best-effort, second) |
| 8 | Feedback sentiment analysis: classifies feedback as positive, negative or neutral. | UC10 | Pre-trained sentiment model (NLP) | Extension (best-effort, first) |
| 9 | Spam and fraud detection: flags suspicious postings for administrator review. | UC9 | Text classification; anomaly detection | Extension (best-effort, last) |

# 3. Literature review

## 3.1. Secondary Research

### 3.1.1. State of the art of job recommender systems

a. Recommender systems: concepts and taxonomy

Recommender systems are software tools and techniques that suggest items likely to be of use to a particular user, thereby mitigating the problem of information overload (Ricci, Rokach and Shapira, 2022). In e-recruitment, the items are vacancies and, in reciprocal settings, candidates. The systematic reviews of Freire and de Castro (2021) and de Ruijt and Bhulai (2021) agree that job recommendation differs from consumer-product recommendation in several respects: a vacancy is a scarce resource that can be filled by only one or a few applicants; preferences are expressed by both sides of the market; and the textual content of postings and CVs is heterogeneous and noisy. Earlier surveys (Al-Otaibi and Ykhlef, 2012; Siting et al., 2012) had already classified the approaches into content-based, collaborative, knowledge-based and hybrid families, a taxonomy that remains broadly applicable today.

b. Content-based filtering and text embeddings

Content-based filtering recommends items whose descriptive features resemble those of items, or profiles, that the user has previously preferred (Lops, de Gemmis and Semeraro, 2011). For jobs, such features include skills, experience, location, salary expectation and free-text descriptions. Classical implementations rely on sparse representations such as TF-IDF and BM25, which are interpretable and underlie keyword-based search, but cannot capture synonymy (for example, "JS" and "JavaScript") or cross-lingual similarity. Dense representations alleviate this limitation. Word embeddings (Mikolov et al., 2013) place semantically related terms close together in a vector space, and transformer-based encoders such as BERT (Devlin et al., 2019) produce context-sensitive representations. Sentence-BERT (Reimers and Gurevych, 2019) adapted this architecture with siamese networks so that sentence-level embeddings can be compared efficiently using cosine similarity, reducing the cost of comparing large collections of texts from hours to seconds.

For Vietnamese, PhoBERT (Nguyen and Nguyen, 2020) provides a monolingual pre-trained model that outperforms multilingual baselines on several Vietnamese language-processing tasks, whereas multilingual sentence encoders such as multilingual-E5 (Wang et al., 2024) and BGE-M3 (Chen et al., 2024) can serve bilingual Vietnamese-English postings. Approximate nearest-neighbour libraries such as FAISS (Johnson, Douze and Jégou, 2021) make retrieval over large vector collections feasible. In the proposed system, embeddings will be stored and searched in PostgreSQL with the pgvector extension; whether exact search or an approximate index (for example HNSW (Malkov and Yashunin, 2020) or IVFFlat) is required at the target scale of 10,000 vacancies will be decided by the benchmarking task (Task 18).

c. Collaborative and hybrid approaches

Collaborative filtering infers preferences from the behaviour of similar users; matrix factorisation became the dominant technique after demonstrating clear accuracy gains in large-scale benchmarks (Koren, Bell and Volinsky, 2009). Nevertheless, collaborative methods depend on abundant interaction data and therefore suffer from the cold-start problem when new users or vacancies enter the system (de Ruijt and Bhulai, 2021). Hybrid recommenders combine content-based and collaborative signals to compensate for the weaknesses of each (Ricci, Rokach and Shapira, 2022). The proposed system adopts a content-based foundation, which functions from the first interaction, and progressively incorporates implicit feedback, namely views (UC14) and saved jobs (UC15), together with explicit feedback (UC10), as the interaction log accumulates. Because a student project will not accumulate meaningful interaction data, the collaborative component is treated as an optional signal and is evaluated only on simulated interaction logs, which the report will state explicitly.

d. Challenges specific to e-recruitment

Three challenges merit particular attention. The first is reciprocity: a suitable recommendation must satisfy the preferences of both the seeker and the employer. Malinowski et al. (2006) proposed a bilateral recommendation approach that takes both sides of the match into account, which motivates the candidate-suggestion extension (AI 6). The second is fairness. Burke (2017) argues that recommendation in multi-sided markets must weigh the interests of several stakeholder groups, while Raghavan et al. (2020) caution that claims about bias mitigation in algorithmic hiring are frequently unsupported by evidence. The reported withdrawal of an experimental recruiting tool by Amazon, after it showed bias against women (Dastin, 2018), illustrates the reputational and ethical stakes. The third is evaluation: offline accuracy metrics such as Precision@K and NDCG (Järvelin and Kekäläinen, 2002) are necessary but insufficient, and should be complemented by user-centred measures of usefulness and trust.

e. Baselines for evaluation

Comparing a neural system with plain keyword matching is a weak test, because keyword matching performs especially poorly on Vietnamese text when diacritics, compound words and word boundaries are handled naively. BM25 (Robertson and Zaragoza, 2009) is a much stronger lexical baseline: the BEIR benchmark showed that it remains hard to beat across heterogeneous retrieval tasks, particularly outside the training domain of dense models (Thakur et al., 2021). The project therefore compares the proposed engine with four baselines: TF-IDF, BM25 over word-segmented Vietnamese text (using VnCoreNLP; Vu et al., 2018), an off-the-shelf multilingual embedding model without fine-tuning, and a rank fusion of BM25 and embeddings. The success criterion is defined against the strongest of these (Section 2).

### 3.1.2. Natural language processing for CV analysis

Automated CV analysis converts unstructured documents into structured records. The pipeline typically comprises text acquisition, segmentation and information extraction. For scanned or image-based CVs, optical character recognition (OCR) engines such as Tesseract (Smith, 2007) recover the text layer, whereas for digital PDF and DOCX files direct text extraction is preferable. The extraction of entities such as institutions, degrees, job titles, skills and dates is formulated as named entity recognition (NER), a sequence-labelling task. Lample et al. (2016) demonstrated that bidirectional LSTM-CRF architectures achieve strong results without hand-crafted features, and Li et al. (2022) survey deep-learning approaches to NER, including those based on pre-trained language models.

Two difficulties are specific to this project: CV layouts are highly variable, and Vietnamese diacritics may be corrupted during OCR. The project therefore combines rule-based section detection with a fine-tuned transformer NER model (PhoBERT for Vietnamese text and a multilingual encoder for English or mixed-language text, with the final choice confirmed by the technical spike of Task 18). A further difficulty is the evaluation data. Models trained and tested on CVs generated from templates tend to learn the template rather than the task, so a high score on synthetic CVs says little about real use. The project therefore treats synthetic CVs as training material only and reports the headline accuracy on a locked test set of real CVs (Section 4.3).

Extracted skills are normalised so that differently phrased skills are treated as equivalent. The ESCO taxonomy (European Commission, 2022) is a natural target, but it is published by a European institution and its coverage of Vietnamese skill labels is expected to be incomplete. The project therefore makes a project skill dictionary, curated from the annotated corpus and publicly available Vietnamese occupational taxonomies, the guaranteed normalisation layer, and treats ESCO alignment (through multilingual embeddings that link Vietnamese phrases to the nearest English ESCO entries) as an optional enhancement. No core target depends on ESCO coverage. The coverage will be quantified in Tasks 16 and 18 and reported in the final report.

### 3.1.3. Explainable AI in recommendation

Explanations in recommender systems serve several aims, including transparency, trust, effectiveness, persuasiveness and satisfaction (Tintarev and Masthoff, 2015). Zhang and Chen (2020) survey explainable recommendation and distinguish model-intrinsic explanations, in which the structure of the model is itself interpretable, from post-hoc explanations generated after prediction, such as LIME (Ribeiro, Singh and Guestrin, 2016) and SHAP (Lundberg and Lee, 2017).

In job matching, a feature-based intrinsic explanation is particularly natural. The match score is decomposed into weighted components, namely skill overlap, semantic similarity of descriptions, experience fit, location and salary compatibility, and is presented as, for instance, "6 of 7 required skills matched". This design avoids the fidelity risk of post-hoc approximations and allows the weights to be tuned and audited. The weights will be selected on a development set that is disjoint from the test set (Section 4.4) and accompanied by a sensitivity analysis. Because recommendations are generated from personal data, the design is also relevant to transparency expectations in data-protection regulation, such as the General Data Protection Regulation (European Parliament and Council, 2016) and Vietnam's Law on Personal Data Protection (National Assembly of Vietnam, 2025a; DLA Piper, 2026). Embedding similarity is retained as one component, so that semantic matching is not sacrificed for interpretability.

### 3.1.4. Development methodology and quality framework

Scrum is an empirical Agile framework in which work is organised into fixed-length sprints, each yielding a potentially releasable increment (Schwaber and Sutherland, 2020). In contrast to plan-driven models, Scrum accommodates the uncertainty that characterises machine-learning work, where model performance cannot be fully predicted at the planning stage. Sommerville (2016) observes that Agile methods suit projects whose requirements evolve, provided that disciplined testing and regular stakeholder feedback are maintained.

For the present project, a hybrid arrangement is proposed. The early phases (initiation, planning, research and design) follow a plan-driven sequence in order to establish a stable architecture and dataset, after which implementation proceeds in eight sprints. Product quality will be assessed against the ISO/IEC 25010 model (ISO/IEC, 2011), which covers functional suitability, performance efficiency, usability, reliability, security and maintainability, and security practice will follow the OWASP Top Ten (OWASP Foundation, 2021).

### 3.1.5. Techniques proposed for the extension functions

The extension functions (AI 4 to AI 9; Table 3) are designed to reuse the core components wherever possible. Similar-job suggestion (AI 4) and candidate suggestion (AI 6) reuse the embedding and similarity-ranking components of Section 3.1.1(b); item-based similarity follows Sarwar et al. (2001). Skill-gap analysis (AI 5) compares the skills extracted from a profile with those required by a target vacancy and builds on the extraction and skill-normalisation components of Section 3.1.2. Feedback sentiment analysis (AI 8) will use a pre-trained sentiment model. Posting content support (AI 7) will use a language model. Spam and fraud detection (AI 9) will use text classification; the only labelled public resource known to the project is the English-language EMSCAD corpus of fraudulent postings (Vidros et al., 2017), so AI 9 can be evaluated on English data only and no claim will be made for Vietnamese postings. These functions will be developed in the priority order of Section 4.5 after the core has been validated.

## 3.2. Research approaches and methodologies

The project adopts a design-science research approach (Hevner et al., 2004), in which a novel artefact, here an explainable job-recommendation system, is built and then rigorously evaluated. Several methods were considered. Secondary research on literature, public documentation and existing platforms is economical and establishes the state of the art, but it cannot reveal the needs of users. Quantitative offline experimentation on annotated datasets yields repeatable and objective measurements of accuracy, although it may not reflect real-world behaviour. Primary research with users captures perceptions of transparency and trust, yet questionnaires are vulnerable to response bias, and interviews, while rich in detail, offer limited generalisability.

Because each method compensates for the weaknesses of the others, a mixed-methods strategy is justified. Secondary research will underpin the design. Quantitative offline evaluation (Precision@K, Recall@K, NDCG@10 and F1) will assess the models against the four baselines, using relevance labels assigned independently by two annotators and paired significance tests (Smucker, Allan and Carterette, 2007). A structured user acceptance test, using the System Usability Scale (Brooke, 1996) complemented by short open-ended questions, will be conducted with a purposive sample (Palinkas et al., 2015) of 15 to 20 participants drawn from final-year students and early-career professionals. Purposive sampling is appropriate because the target population is well defined and the aim is formative evaluation rather than statistical generalisation; SUS results will therefore be reported with a 95% confidence interval rather than as a point estimate alone. Because the CV donors, the second annotator and the usability participants fall outside the normal teaching context of the university, clearance from the Research Ethics Committee will be obtained before any contact takes place.

## 3.3. Related Works

LinkedIn Jobs. LinkedIn generates job recommendations from profile information, stated preferences and signals from job-search activity such as viewing or saving a job (LinkedIn, 2026a). It also offers job-match insights that summarise how the qualifications in a member's profile and resume compare with the required and preferred qualifications of a vacancy, with a more detailed match level reserved for premium members (LinkedIn, 2026b). The platform therefore indicates that explanation in job matching is both valuable and feasible. Its professional graph and interaction data operate at a scale beyond the scope of an academic project.

TopCV. TopCV started as an online CV builder and has evolved into a recruitment-technology platform for the Vietnamese market that combines CV creation, a job portal and AI-supported matching between candidates and employers (TopCV, 2026). Its trajectory illustrates local interest in CV-centred workflows and suggests the relevance of automated CV understanding (AI 1) to the Vietnamese context.

VietnamWorks. VietnamWorks documents an "AI Candidates Recommendation" feature that analyses the requirements of a posted vacancy, suggests candidates whose profiles match, and provides scoring and evaluation to support screening (VietnamWorks, 2026). This employer-side capability corresponds closely to the candidate-suggestion extension of the present project (AI 6).

Academic work. At research level, Malinowski et al. (2006) proposed a bilateral recommendation approach to job matching, while the reviews by Freire and de Castro (2021) and de Ruijt and Bhulai (2021) catalogue the algorithmic approaches in use. Read together with the literature on explanation (Tintarev and Masthoff, 2015; Zhang and Chen, 2020), these studies indicate an opportunity for an openly documented, reproducible system in which CV understanding, hybrid matching and per-recommendation explanation are integrated and evaluated with real users.

Table 4 summarises only what the cited public documentation confirms and states the gap that the proposed system addresses. Features that a source does not mention are not listed, because their absence from the documentation does not show that the platform lacks them. Task 3 will verify these entries by hands-on inspection where access permits, and the verified results will replace this table in the final report.

Table 4: Comparison of similar products with the proposed system

| Platform | Capability confirmed by the cited source | Relevance to this project | Gap addressed by the proposed system |
|---|---|---|---|
| LinkedIn Jobs | Recommendations from profile, preferences and job-search activity (LinkedIn, 2026a); job-match insights, with a more detailed level for premium members (LinkedIn, 2026b) | Shows that match explanation is valuable and feasible | An openly documented weighted score and rationale for every recommendation (AI 3), with auditable weights and no premium tier |
| TopCV | CV builder and AI-supported matching for the Vietnamese market (TopCV, 2026) | Shows local demand for CV-centred workflows | Automated extraction from an uploaded CV with mandatory user confirmation (AI 1), evaluated on real Vietnamese and English CVs |
| VietnamWorks | Candidate recommendation for employers, with scoring and evaluation to support screening (VietnamWorks, 2026) | Employer-side counterpart of AI 6 | A reproducible, consent-based candidate suggestion prototype (AI 6) that reuses the seeker-side engine |
| Academic systems | Bilateral matching (Malinowski et al., 2006); algorithm catalogues (Freire and de Castro, 2021; de Ruijt and Bhulai, 2021) | Establish the state of the art | An integrated, openly evaluated pipeline (CV understanding, hybrid matching, explanation) in a bilingual Vietnamese-English setting, tested against strong baselines |

# 4. Objectives

## 4.1. Requirements Analysis and System Design

4.1.1 Produce a validated requirements specification, UML and database models, a system architecture and low-fidelity wireframes that together provide a complete blueprint for use cases UC1–UC15 and AI functions 1–9.

4.1.2 Extend the literature review of Section 3 with a deeper synthesis of recommender systems, natural language processing for CV analysis and explainable AI. [Task 15, 5 days]

4.1.3 Verify the comparable platforms of Section 3.3 in order to identify functional gaps, using a stated set of comparison criteria and, where access permits, hands-on inspection of each platform. [Task 3, 4 days]

4.1.4 Specify functional and non-functional requirements, model the use cases and validate the specification with the supervisor. [Task 17, 5 days]

4.1.5 Carry out a technical spike on OCR, multilingual embedding models and pgvector, and fix the computing environment (hardware) used for model training and for the response-time measurement. [Task 18, 5 days]

4.1.6 Design the system architecture, the relational database (ERD) and the AI pipeline (Figure 2). [Tasks 21-23, 10 days]

4.1.7 Design low-fidelity wireframes for the job seeker, employer and administrator interfaces. [Task 24, 4 days]

4.1.8 Prepare the research ethics application, the project plan, the risk register and the quality plan. [Tasks 8–13, 13 days]

## 4.2. Development of the Core Recruitment Platform

4.2.1 Deliver a web platform that implements account management, profile management, vacancy posting, administration and feedback (UC1–UC6 and UC8–UC13), enforces role-based access control with hashed credentials, and forms the data foundation on which the AI modules operate. UC7 (Recommend jobs) is delivered by the matching engine (Section 4.4.1).

4.2.2 Set up the Git repository, the containerised development environment and the continuous-integration pipeline. [Sprint 1]

4.2.3 Implement registration, email verification, authentication and password recovery (UC1–UC5). [Sprint 1]

4.2.4 Implement creation, update and deletion of job seeker profiles, including CV file upload and access-controlled storage with file-type and size validation (UC6, UC11–UC13). [Sprint 2]

4.2.5 Implement vacancy posting, the administration console and the feedback function (UC8–UC10). [Sprint 3]

## 4.3. Automated CV Analysis (AI 1)

4.3.1 Develop a module that extracts education, skills and work experience from uploaded CVs and pre-fills the profile for user confirmation, achieving an entity-level micro-F1 of at least 0.80 on the locked real-CV test set defined in 4.3.2. The module will remove photographs, date of birth, gender and marital status before any text is embedded or stored for matching.

4.3.2 Data plan (real, public and synthetic data). The evaluation of AI 1 must not rest on synthetic CVs alone, because template-generated CVs let a model learn the template instead of the task. The data are therefore organised as follows.

Real CVs. The target is 35 real CVs (Vietnamese, English and mixed-language), of which 25 form a locked test set, never used for training or tuning, and 10 form a validation set; the test set is locked at the end of Sprint 3, before any model is trained. They are donated by consenting volunteers recruited through final-year student groups, alumni mailing lists and the student's own contacts, through neutral channels and not through students taught by the supervisor, to avoid undue influence. Each donor signs an informed-consent form covering annotation, storage, disclosure of the redacted CV to a second annotator (who signs a confidentiality undertaking) and use in the project report; names, contact details, photographs and dates of birth are manually redacted before annotation; files are held on encrypted, access-controlled university-approved storage (the location is stated in the ethics application, and the cross-border transfer rules of Vietnam's Law on Personal Data Protection are checked if any copy leaves Vietnam) and deleted or irreversibly anonymised at project closure (Section 5.3). Collection starts only after ethics clearance and runs in the background from 17 March to 11 May 2027. If fewer than 35 are obtained, the minimum acceptable test set is 15 CVs, and results will carry bootstrap confidence intervals. The annotation schema (entity types: institution, degree, period, job title, employer and skill) and the matching rule (strict span and type) are fixed in the annotation guideline before annotation starts.

Public data. Public CV and job-posting datasets are used only where the licence permits research use; each is recorded in a licence register (Task 16). No website is scraped in breach of its terms of service.

Synthetic CVs. About 400 synthetic CVs are generated from at least 12 distinct layouts, with varied section order, language mix, diacritic noise and simulated scan artefacts, and paraphrased text to reduce template regularity. Splits are made by template (leave-template-out), so test templates are unseen at training time. Synthetic data are used for training and augmentation only.

Reporting. Results are reported separately for real, public and synthetic data, for Vietnamese and English, and for digital and scanned CVs. The headline figure is the real-CV test result.

Annotation effort and agreement. Annotating one CV is estimated at 25 minutes and redaction at 10 minutes, so 35 real CVs need about 20 hours; at least 12 CVs (drawn from the test and validation sets) are double-annotated by a second annotator (about 5 further hours), and entity-level agreement (F1 between annotators) and token-level Cohen's kappa (Cohen, 1960) are reported. The annotation guideline and the redaction procedure are drafted as part of the ethics application in Task 8; the opening of recruitment and annotator training are handled in Task 19 (3 days); CVs are annotated in batches as they arrive (about half a day per sprint in Sprints 1 to 3), and the last CVs, received by 11 May 2027, are annotated in Sprint 3 (about 2 days) before the test set is locked. Collection progress is checked on 29 April 2027: if fewer than 20 real CVs have been received by then, the additional recruitment channels named in Risk R15 are opened and the supervisor is informed, rather than waiting until the 11 May deadline.

If between 25 and 34 real CVs are received, 25 form the locked test set and the remainder form the validation set.

Contingency. If between 15 and 24 real CVs are received, all of them form the locked test set and validation uses public and synthetic data instead of real CVs; the F1 result is then reported as exploratory rather than confirmatory, with the smaller test set stated as a limitation.

Fallback. If ethics clearance is not granted by 16 April 2027, or fewer than 15 real CVs have been received by 11 May 2027, AI 1 is trained and tested on public and synthetic data only, the F1 target is reported as non-confirmatory, and the limitation is stated in the final report.

4.3.3 Build the text-acquisition pipeline (direct PDF and DOCX extraction, with OCR as a fallback for scanned CVs), the text-cleaning step and the removal of personal attributes. [Sprint 4]

4.3.4 Train the named entity recognition (NER) model on Vietnamese and English CVs, and compare it with a rule-based baseline; a monolingual model (PhoBERT) will be compared with a multilingual encoder, and results reported per language. The 0.80 F1 target will be reviewed with the supervisor once the first batch of real CVs has been annotated, because no real CVs are available at the Task 18 spike. [Sprint 4]

4.3.5 Integrate the module into UC11 with a minimal user-confirmation screen on which every extracted field can be accepted or edited. [Sprint 4]

4.3.6 Evaluate extraction on the locked test set and analyse errors by CV type (digital and scanned). [Sprint 4]

A first version of the skill dictionary and the rule-based vacancy-skill matcher is delivered in Sprint 5, because AI 3 depends on it; ESCO alignment and refinement remain in Sprint 7.

4.3.7 Normalise the skills extracted from CVs and job postings to the project skill dictionary and, where feasible, align them to ESCO; refine the confirmation screen. The required skills of a vacancy are read from its structured skill field where one exists and otherwise matched against the skill dictionary by rules; no NER model is trained on postings, and the matcher is checked on 100 postings annotated by the student (about 5 hours). The skill dictionary is built from the training and validation portions only; skills first seen in test CVs or test vacancies are not added. [Sprint 7, moved from Sprint 4 to relieve its workload]

## 4.4. Explainable Job Recommendation (AI 2 and AI 3)

4.4.1 Implement a hybrid recommendation engine that ranks vacancies for each job seeker and presents, for every recommendation, a match percentage and a rationale. The provisional target is a relative improvement of at least 5% in NDCG@10 over the strongest of four baselines and of at least 10% over BM25 (Section 2). The target will be reviewed after the technical spike (Task 18), the baseline experiments (Sprint 5) and the development-set labelling (Sprint 6); any change will be agreed with the supervisor and documented.

4.4.2 Baselines. Implement four baselines: (1) TF-IDF; (2) BM25 over Vietnamese word-segmented text, with diacritics preserved and a diacritic-normalised variant; (3) an off-the-shelf multilingual embedding model without fine-tuning, using the model selected by the Task 18 benchmark (Section 4.4.5); and (4) a reciprocal-rank fusion of BM25 and embeddings. The strongest baseline is identified on the development queries only in Sprint 6, once the development set has been labelled. (Implementation in Sprint 5; selection in Sprint 6)

4.4.3 Corpus. Effectiveness experiments use about 1,500 real, de-duplicated vacancies drawn from licence-permitting public datasets and postings supplied with the owner's permission; the sources are named in the licence register (Task 16), and the Vietnamese-English split of vacancies and queries is reported so that the bilingual claim can be tested per language. The 10,000-vacancy performance test (Task 39) enlarges this corpus with perturbed copies of real postings; these copies are used for load testing only and never for effectiveness claims.

4.4.4 Relevance judgements. Build an independently labelled relevance set as follows.

Queries: 30 evaluation queries, namely 15 profiles of consenting volunteers and 15 synthetic profiles covering several occupational families. They are split into 10 development queries (used for baseline selection and for tuning the scoring weights) and 20 test queries (used once, for the final comparison); no query appears in both sets. The 15 real profiles are drawn from the 35 CV donors of Section 4.3.2, not from a separate recruitment: at most the 10 validation-set donors may supply development queries, and any profile drawn from the 25 locked test CVs may appear only in the 20 test queries, never in the 10 development queries, so no test CV is used for tuning. If fewer than 15 real profiles are available, the shortfall is filled with synthetic profiles and the split is reported as such.

Pooling: for each query, the top 10 results of each of the four baselines and of the proposed engine are merged and de-duplicated, giving an estimated 25 vacancies per query and about 750 query-vacancy pairs. Because tuning the weights changes the rankings, a top-up round judges the new top-10 results of the tuned engine on the development queries before the weights are frozen; the test pool is built only from the frozen systems. Unjudged documents are treated as non-relevant, and the share of judged results in the top 10 is reported.

Annotators: two annotators judge every pair on a four-point graded scale (0 to 3), blind to which system retrieved the pair and without access to the system's scoring components. The second annotator is an independent peer with recruitment or IT knowledge, recruited under the ethics application.

Effort: about 2 minutes per pair (a full CV and a full posting are read), so about 25 hours per annotator (50 hours in total). The development set (about 250 pairs, 8 hours) is labelled at the start of Sprint 6, with a half-day top-up round after tuning, and the test set (about 500 pairs, 17 hours, two working days) in Sprint 7; the second annotator works in parallel on the same schedule.

Agreement: quadratic-weighted Cohen's kappa is reported, with a target of at least 0.60 after a calibration round on 40 pairs; disagreements of two or more grades are discussed and resolved, and the mean grade is used as the gain in NDCG.

4.4.5 Benchmark alternative multilingual embedding models — the candidates are BGE-M3 (Chen et al., 2024) and Multilingual E5 (Wang et al., 2024) — and prototype similarity-based retrieval in pgvector. [part of Task 18]

4.4.6 Implement the hybrid matching and ranking engine (AI 2) with a defined cold-start strategy: content-based scoring for new users and vacancies, and collaborative signals added only when sufficient simulated or real interactions exist. [Sprint 5]

4.4.7 Implement weighted scoring, the explanation generator (AI 3) and the recommendation interface (UC7). The scoring weights are tuned only on the 10 development queries and then frozen before the test queries are evaluated, with a sensitivity analysis. [Sprint 6]

4.4.8 Implement viewing (UC14) and saving (UC15) of vacancies. [Sprint 7, moved from Sprint 6]

Figure 2: Conceptual AI pipeline of the proposed system

## 4.5. Extension AI Services (AI 4 to 9)

4.5.1 Extend the platform with extension prototypes in the following priority order: AI 4, AI 5, AI 6, AI 8, AI 7, AI 9. AI 4, AI 5 and AI 6 are committed; AI 8, AI 7 and AI 9 are best-effort and are attempted only in unused capacity of Sprint 8 and the contingency buffer; otherwise they are documented as design-level future work. Because Sprints 4 to 6 carry more work than their time-boxes allow, part of their scope has been moved in advance into Sprint 7 (4.3.7, 4.4.8, test-set labelling), which is therefore a core-completion sprint. At the review at the end of Sprint 6 (18 June 2027) and again at the end of Sprint 7 (30 June 2027), if any core module (AI 1, AI 2 or AI 3) has not been implemented and subjected to a preliminary evaluation, or if its target is at risk, the remaining sprint capacity is devoted to the core modules and the best-effort extension services (AI 9, AI 7 and AI 8) are removed from scope in that order. If a core module is still at risk at the Sprint 7 review, AI 6 and then AI 5 may also be removed, in that order and with the supervisor’s agreement; AI 4 and the core deliverables are not removed.

4.5.2 Implement similar-job suggestion (AI 4) in Sprint 7, capped at 2 days, reusing the core embeddings.

4.5.3 Implement skill-gap analysis (AI 5) and candidate suggestion (AI 6) in Sprint 8, reusing the extraction and embedding components.

4.5.4 If capacity remains, implement feedback sentiment analysis (AI 8), job-posting content support (AI 7) and spam and fraud detection (AI 9). AI 9 will be trained and evaluated on the English EMSCAD corpus only (Vidros et al., 2017), with no claim for Vietnamese postings.

## 4.6. Testing and Evaluation

4.6.1 Verify that every use case meets its acceptance criteria and evaluate the AI modules against their targets, so that no critical defect remains open at release. Evaluation scripts are written during the sprints so that the testing phase only executes them.

4.6.2 Define the testing requirements, the acceptance criteria and the test plan. [Task 36, 3 days]

4.6.3 Perform unit tests for back-end services, data validation and model-wrapper functions. [Task 37, 3 days]

4.6.4 Perform integration and system tests covering the complete user journeys of all actors, including accessibility checks (keyboard navigation and contrast) and Vietnamese-English language switching. [Task 38, 3 days]

4.6.5 Measure the median and 95th-percentile response time when ranking 10,000 vacancies and generating the explanations, for one user and for 10 concurrent users (target: median below two seconds) on the hardware fixed in Task 18, with the embeddings of the 10,000 vacancies and of the confirmed profile pre-computed in pgvector, and review the system against the OWASP Top Ten. [Task 39, 2 days]

4.6.6 Evaluate the AI models offline using Precision@K, Recall@K and NDCG@10 on the 20 test queries, including an ablation of each scoring component, a separate analysis of new-user (cold-start) cases, simulated by withholding interaction history and optional profile fields because no live users exist at evaluation time, a counterfactual fairness check, and paired significance tests against the baselines. [Task 40, 4 days]

4.6.7 Conduct a usability evaluation with 15-20 participants after ethics clearance, using the System Usability Scale (target: mean score of at least 70) and additional items on the clarity and trustworthiness of the explanations. [Task 41, 4 days]

4.6.8 Resolve defects and refine the system according to the test results. [Task 42, 2 days]

## 4.7. Project Closure and Documentation

4.7.1 Deliver the final project report, the user and deployment documentation and a demonstration of the system.

4.7.2 Write the final project report. [Task 44, 7 days]

4.7.3 Prepare the documentation, the demonstration and the presentation, hold the feedback session and incorporate the feedback. [Tasks 45-47, 7 days]

## 4.8. Project framework and methodology

The project will employ the Scrum framework (Schwaber and Sutherland, 2020), adapted for an individual project, within the hybrid arrangement of Section 3.1.4. The project runs from 1 January 2027 to 31 August 2027, spanning 243 calendar days, of which 164 are working days once weekends and Vietnamese public holidays falling on weekdays are excluded: New Year's Day (1 January), the Lunar New Year (Tet) break (4-10 February 2027, as announced by the Ministry of Home Affairs; Government of Vietnam, Ministry of Home Affairs, 2026), Hung Kings' Commemoration Day (16 April 2027) and Reunification Day (30 April 2027). A compensatory day off on Monday 3 May 2027 for 1 May, which falls on a Saturday, is expected but is to be confirmed against the official notice; Table 6 already allows for it, so the contingency buffer is one day (Task 34). Tuesday 27 July 2027 (War Veterans and Martyrs' Day) falls within the testing phase and is treated as a working day in the project calendar, as the project is executed by a single student; Task 39 is therefore scheduled as planned. The early phases (initiation, planning, research and design) follow a plan-driven sequence between 4 January and 8 April 2027. Implementation then proceeds across eight sprints, followed by the formal testing tasks of Section 4.6, usability evaluation, defect resolution and project closure (Table 6).

Each sprint is a time-box of eight working days. Task-level effort in Sections 4.2 to 4.5 is allocated to the sprint named in square brackets. The workload of Sprints 4 to 6 has been reduced in advance, not at the review: the skill-normalisation step, the final confirmation screen, UC14-UC15 and the test-set labelling are scheduled in Sprint 7, and only a minimum viable version of each increment is planned for Sprints 4 to 6. Any remaining overrun is carried to the contingency buffer or taken from the extension capacity under the rule of 4.5.1.

The student acts as developer and product owner, whereas the supervisor acts as the principal stakeholder who reviews the increment at the end of every sprint. A prioritised product backlog is maintained in a task-tracking tool, and source code is managed in a Git repository with automated checks on each commit. A task meets the Definition of Done when it passes the automated checks and its acceptance criteria. Table 5 summarises the proposed technology stack; the choices concerning embeddings, retrieval and OCR are working hypotheses that will be confirmed or revised by the technical spike (Section 4.1.5; Task 18).

Figure 3 presents the high-level architecture of the system, which is organised into four layers. The Presentation Layer is a React web application serving the job seeker, employer and administrator interfaces. The Application Service Layer exposes the platform functions as FastAPI REST services and enforces role-based access control. The AI & Processing Layer contains the three core AI modules: CV parsing and extraction (AI 1), hybrid matching and ranking (AI 2), and weighted scoring with explanation generation (AI 3). The Data Layer stores relational data in PostgreSQL and CV and vacancy embeddings in pgvector, while uploaded CV files are held in access-controlled storage; the AI modules reach both only through the service layer.

Figure 3: High-Level System Architecture of the Job Recommendation System

Table 5: Proposed technology stack

| Layer | Proposed technology | Justification |
|---|---|---|
| Front end | React with TypeScript | Component-based, widely used, supports responsive interfaces for three roles |
| Back end and API | Python (FastAPI) | Shares a language with the machine-learning libraries; asynchronous and well documented |
| Background processing | Task queue with a worker process (for example Celery or RQ) and a message broker (for example Redis or RabbitMQ). | OCR, NER and embedding are CPU-intensive and must not block API requests |
| Database | PostgreSQL with the pgvector extension | Stores relational data and embedding vectors in one system, simplifying deployment |
| File storage | Access-controlled storage for uploaded CVs | CVs contain personal data; uploads are restricted by file type and size and scanned before parsing. |
| CV processing | PDF and DOCX parsers; Tesseract OCR as fallback | Handles digital and scanned CVs |
| NER and Vietnamese NLP | PhoBERT (or a multilingual encoder) fine-tuned for NER, with VnCoreNLP word segmentation; custom rules for section detection | PhoBERT is monolingual, so a multilingual encoder is evaluated for English and mixed-language CVs; availability of a trained Vietnamese spaCy pipeline is not assumed |
| Skill normalisation | Project skill dictionary (guaranteed); ESCO alignment (optional) | Equivalence of differently phrased skills; ESCO Vietnamese coverage to be quantified |
| Embeddings | Multilingual Sentence-Transformers model, to be selected by the benchmark (Task 18) | Encodes CVs and vacancies as vectors for semantic matching (AI 2); the vectors are stored and searched in pgvector |
| Retrieval baselines | TF-IDF and BM25 implementations; off-the-shelf multilingual embeddings | Strong, reproducible comparison points (Section 4.4.2) |
| Explanation and scoring | Weighted feature-based scoring | Intrinsic interpretability; auditable weights |
| Language model (AI 7) | Hosted or local model, to be selected | Drafting of job descriptions; cost and privacy to be assessed |
| Email | SMTP or a transactional-email service | Delivers verification and reset messages (UC2, UC4) |
| Testing | pytest, an end-to-end test framework and a load-testing tool | Supports Tasks 37-40 |
| DevOps and management | Git, Docker, GitHub Actions, task board | Reproducible builds and continuous integration |
| Computing environment | To be specified in the technical spike (Task 18): hardware used for model training and for the response-time measurement | Makes the performance target of Task 39 reproducible |

# 5. Legal, Social, Ethical and Professional

A recruitment-oriented AI system processes personal data, some of which becomes sensitive once it is disclosed in a curriculum vitae (CV). Such a system also influences access to livelihood and, if designed carelessly, may reproduce discrimination at scale. The legal, social, ethical and professional dimensions are therefore integral to the design rather than a peripheral formality. This section explains how each dimension will be addressed and identifies the use cases (UC1–UC15) and AI modules (AI 1–AI 9) that carry the corresponding safeguards.

The principal aim of the project is to help job seekers find suitable employment efficiently and, through the extension function AI 6, to assist employers in identifying suitable candidates, while keeping every recommendation transparent and every decision under human control. The principal benefit is a reduction in search effort and information asymmetry. The principal risks are privacy infringement, biased ranking and misuse of the platform. Identifying and mitigating these risks at the outset is essential if the system is to comply with applicable law, respect its users and meet the standards expected of a computing professional.

One design principle follows from the prioritisation in Section 2.2: AI 4 to AI 9 are extension prototypes, of which the best-effort AI 9, AI 7 and AI 8 may be removed from scope first, in that order, and AI 6 and AI 5 thereafter if a core module is at risk (Section 4.5). No safeguard that is essential to legal compliance therefore depends on an extension module. Wherever an extension module reinforces a safeguard, a non-AI control provides the baseline.

## 5.1. Legal

Four legal issues require attention:

Personal data protection. The system collects names, contact details, education and employment histories, and derives further data from them. These derived data include interaction records (views, UC14; saved vacancies, UC15; feedback, UC10) and profile embeddings held in PostgreSQL with the pgvector extension.

In Vietnam, personal data processing is governed by Law No. 91/2025/QH15 on Personal Data Protection (National Assembly of Vietnam, 2025a), which took effect on 1 January 2026 and is supplemented by Decree No. 356/2025/ND-CP (DLA Piper, 2026; Government of Vietnam, 2025). The project is supervised by a United Kingdom university and may involve users located abroad. The UK Data Protection Act 2018 and the General Data Protection Regulation (GDPR) (European Parliament and Council, 2016; UK Parliament, 2018) are therefore adopted as complementary benchmarks. The relevant principles are lawful basis, purpose limitation, data minimisation, storage limitation and the right to erasure. They are operationalised as follows:

Data minimisation. Profile fields are confined to education, skills, experience and expectations (UC11), and AI 1 extracts only education, skills and work experience (Section 4.3.1).

Purpose limitation. Interaction data are used to improve recommendations (AI 2), and feedback is used to evaluate service quality (UC10, with AI 8 where implemented).

Erasure. UC13 will be specified so that deletion removes not only the profile record but also the stored CV file, the derived embedding and the associated interaction data. The right to erasure is qualified rather than absolute under both regimes, so UC13 is the principal but not the sole mechanism. Requests from users who hold no job seeker profile, such as employers, are handled by the administrator through UC9.

Lawful basis and transparency. Informed consent and a privacy notice are presented at registration (UC1), and the consent of a job seeker to be visible to employers is recorded separately (UC6, UC11).

Storage limitation. A retention period for inactive accounts, uploaded CVs and interaction logs will be defined in the requirements specification (Task 17), and deletion will cover the vector index; backups will be overwritten in line with the same schedule.

Impact assessment. A data protection impact assessment, proportionate to an academic prototype, will be completed as part of the ethics application (Task 8), before recruitment of CV donors opens (Task 19) and before any real personal data are processed.

Automated decision-making and non-discrimination. Article 22 of the GDPR restricts decisions based solely on automated processing that produce legal or similarly significant effects. The Vietnamese Labour Code prohibits discrimination in employment (National Assembly of Vietnam, 2019). The system is therefore designed so that no consequential decision is taken without human involvement. AI 2, AI 3 and AI 6 produce advisory rankings only. No module, including AI 9, rejects a candidate, suspends an account or removes a vacancy automatically. AI 9 merely flags suspicious postings for administrator review (UC9). Protected attributes are excluded from the scoring features. The UK Equality Act 2010 offers a comparable benchmark (UK Parliament, 2010). Recruitment systems are also classified as high-risk under the EU Artificial Intelligence Act (European Parliament and Council, 2024); its transparency and human-oversight requirements are adopted as a further design benchmark. The Digital Omnibus on AI (European Parliament and Council, 2026) postpones the Annex III high-risk obligations to 2 December 2027, after the end of this project, so the Act serves as a design benchmark only. Vietnam's Law on Artificial Intelligence (Law No. 134/2025/QH15, in force since 1 March 2026; National Assembly of Vietnam, 2025b) may also apply to this system; whether recruitment support falls within the list of high-risk AI systems in Decision No. 33/2026/QD-TTg (Prime Minister of Vietnam, 2026) will be checked in Task 17, and the human-oversight and transparency measures of this design are intended to meet the corresponding duties.

Intellectual property and licensing. All frameworks, pre-trained models, taxonomies and datasets will be used in accordance with their licences, recorded in a licence register (Task 16). The terms of service of any hosted language model considered for AI 7 will be reviewed before adoption. The project will not scrape third-party websites in breach of their terms of service. Training and evaluation corpora will instead be drawn from public datasets whose licences permit research use, from postings supplied with the owner's permission, from CVs donated with informed consent, and from synthetic data (Section 4.3.2). The project is developed solely for academic assessment and has no commercial distribution; any future deployment would require a fresh legal review.

Cybersecurity. The Law on Cybersecurity (Law No. 116/2025/QH15, in force since 1 July 2026 and replacing the 2018 law; National Assembly of Vietnam, 2025c) and good security practice require the protection of user data. Passwords will be stored as salted one-way hashes, and registration, login and recovery will rely on email verification (UC1–UC5). Traffic will be encrypted in transit. Access will be governed by role-based access control on the principle of least privilege (Section 4.2.1). Uploaded CVs will be held in access-controlled storage (Section 4.2.4) and treated as untrusted input: file type and size are validated, files are scanned before parsing, and extracted text is processed as data and never as instructions. The system will be reviewed against the OWASP Top Ten (OWASP Foundation, 2021) in Section 4.6.5, paying particular attention to broken access control, cryptographic failures, injection, and identification and authentication failures.

## 5.2. Social

The project may contribute to modest societal change by shortening the time needed to find suitable work and by widening access to opportunities, particularly for graduates and career changers who lack professional networks. Three social considerations are addressed:

Accessibility and inclusion. The interface will follow responsive and accessible design principles (readable contrast, keyboard navigation, plain language) and will support Vietnamese and English, so that users with differing digital skills can participate. Users without a prepared CV may still create a profile manually.

Labour-market effects and over-reliance. An opaque ranking might discourage users from exploring roles that the algorithm undervalues. Showing the rationale for every score, and permitting users to browse beyond the recommended list, preserves human agency.

Potential for abuse. The platform is open to misuse, including fraudulent or deceptive vacancies, keyword stuffing in CVs and harvesting of candidate data by malicious accounts. Mitigations include verified employer accounts, rate limiting, restricted visibility of candidate information and administrator review of reported postings (UC9), reinforced by spam and fraud detection (AI 9) if it is implemented.

## 5.3. Ethical

Ethical responsibility is central because recommendations may affect individuals' careers. Four principles guide the project.

Fairness and bias. Historical hiring data may encode discrimination, as the case reported by Dastin (2018) illustrates, and Raghavan et al. (2020) show that bias claims in algorithmic hiring require careful substantiation. The system will not use gender, age, ethnicity, marital status, photographs or other protected attributes, nor obvious proxies such as names, as inputs.

Location, expected salary and experience are job-relevant but may act as indirect proxies. They are therefore retained only as transparent, weighted components of AI 3. They are examined through the ablation and the counterfactual fairness check of Section 4.6.6, which compares recommendation quality across synthetic profiles that differ only in protected attributes and in proxy cues such as names, pronouns, graduation year and photographs (Appendix C). Such an audit cannot guarantee the absence of bias in real-world use, and pre-trained embedding models may themselves carry bias. The findings will therefore be reported together with these limitations.

Transparency and accountability. Every recommendation carries a score and a rationale (AI 3), computed from auditable weighted components, so that the explanation is intrinsic to the computation rather than a post-hoc approximation (Section 3.1.3). Data extracted from a CV by AI 1 must be confirmed or corrected by the user on the confirmation screen (UC11, Section 4.3.5, Section 4.3.7) before it enters the profile, the profile embedding or any matching. Job-description text and auto-generated tags proposed by AI 7 remain editable by the employer, who retains control over what is published (UC8). The outputs of AI 9 are flags rather than decisions, and accountability for any resulting action rests with the administrator (UC9).

Privacy and consent. Model development will use public, anonymised, donated or synthetic data, and any data containing personal information will be anonymised before annotation (Section 4.3.2). Any real CV will be used only with the owner's informed consent, and donors may withdraw their CV until the point stated in the information sheet. Job seekers may delete their data at any time (UC13). AI 6 will operate only on profiles whose owners have been informed of, and have agreed to, their visibility to employers. If a hosted language model is selected for AI 7, only employer-authored vacancy text will be submitted and no candidate data will be transmitted. At project closure, any real personal data will be deleted or irreversibly anonymised in accordance with university research-data policy.

Research ethics. Three activities involve people outside the normal teaching context of the university: CV donation (Section 4.3.2), relevance annotation by an independent second annotator (Section 4.4.4) and user acceptance testing with 15-20 participants (Section 4.6.7). One application covering all three, with the participant information sheet, informed-consent form, confidentiality undertaking for the second annotator, redaction and data-storage protocol, data protection impact assessment and draft usability questionnaire attached, will be prepared and submitted to the Research Ethics Committee at the start of the planning phase (Task 8, 22-26 January 2027), before any recruitment or contact. The committee's review lead time has not yet been confirmed with the faculty. The plan assumes clearance by 16 March 2027, before the real-CV recruitment of Task 19 (clearance later than 16 April 2027 triggers the fallback of Section 4.3.2), and the schedule will be corrected as soon as the faculty confirms the lead time. If clearance is delayed (Risk R7), real-CV collection will be postponed, work will continue on public and synthetic data, and the contingency of expert heuristic evaluation will replace user acceptance testing in agreement with the supervisor; any human involvement in that evaluation will likewise be subject to clearance or confirmed exemption. Participation will be voluntary and based on informed consent, responses will be anonymised, participants may withdraw at any time, and the information sheet will state the point beyond which anonymised data can no longer be identified and removed. The application also states where the data will be stored and covers the disclosure of redacted CVs to the second annotator. No testing with people will begin until clearance has been granted.

## 5.4. Professional

The project will adhere to the BCS Code of Conduct (BCS, 2022), whose principles are public interest, professional competence and integrity, duty to the relevant authority and duty to the profession. It will also adhere to the ACM Code of Ethics and Professional Conduct (ACM, 2018). The ACM provisions of particular relevance are those on avoiding discrimination (1.4), respecting privacy (1.6), evaluating systems and their impacts comprehensively (2.5) and designing secure systems (2.9). In practical terms:

Quality assurance. Unit tests (Section 4.6.3), integration and system tests (Section 4.6.4), performance measurement and OWASP Top Ten review (Section 4.6.5), offline AI evaluation (Section 4.6.6) and user acceptance testing (Section 4.6.7) will be planned and recorded. Product quality will be assessed against ISO/IEC 25010 (ISO/IEC, 2011), notably functional suitability, security, usability (including accessibility) and performance efficiency.

Engineering practice. Version control (Git), continuous integration (GitHub Actions), design documentation and secure coding conventions informed by the OWASP Top Ten will be applied throughout. As this is an individual project, code review takes the form of structured self-review against the Definition of Done. It is complemented by the supervisor's review of each increment at the end of every sprint.

Reproducibility and academic integrity. Datasets, random seeds, model versions and evaluation scripts will be documented so that results can be reproduced. All sources will be referenced, and the use of generative AI tools will be declared in accordance with university policy.

Risk and project management. A risk register (Appendix B) will be reviewed at every sprint review. Risks R3 (biased recommendations), R6 (privacy breach), R7 (delay in ethics clearance), R9 (unavailability or cost of external LLM services for AI 7), R13 (licensing and personal data in public datasets), R14 (malicious or malformed CV uploads) and R15 (too few real CVs) bear directly on this section. Progress will be reported to the supervisor regularly.

# 6. Planning (see Appendix A)

The project will be managed with the Scrum framework (Schwaber and Sutherland, 2020), embedded in a phase-based plan of the kind familiar from the Enterprise Web Software Development and Software Lifecycle modules. This hybrid arrangement, justified in Section 3.1.4 and elaborated in Section 4.8, applies a plan-driven sequence to the initiation, planning, research and design phases and iterative delivery thereafter. Scrum is appropriate because model quality, data availability and user feedback are uncertain at the outset and are best managed through short, time-boxed iterations with frequent inspection and adaptation.

The product backlog is prioritised using the MoSCoW technique (Clegg and Barker, 1994). Must have: UC1–UC8, UC11–UC15 and the core AI functions AI 1, AI 2 and AI 3. Should have: UC9, UC10, AI 4, AI 5 and AI 6. Could have: AI 7, AI 8 and AI 9. The core group (AI 1–AI 3) is therefore Must have, the committed extensions are Should have, and the best-effort extensions are Could have. At the start of each sprint, the items to be implemented are selected from the backlog, decomposed into tasks and estimated. At the end, the increment is demonstrated to the supervisor and the backlog is reprioritised in the light of feedback. Each sprint is time-boxed to eight working days, well within the one-month ceiling of the Scrum Guide (Schwaber and Sutherland, 2020).

Although UC9 and UC10 are Should have, they are delivered in Sprint 3 alongside UC8 because they share the administration and feedback infrastructure that forms part of the data foundation (Section 4.2.1). The Must-have AI modules then follow in dependency order (Sprints 4 to 6). Sprint 7 is a core-completion sprint that absorbs the work moved in advance from Sprints 4 to 6 (Section 4.5.1) and delivers AI 4; Sprint 8 delivers AI 5 and AI 6, with AI 8, AI 7 and AI 9 attempted only in spare capacity. If a core module is at risk at the Sprint 6 or Sprint 7 review, the remaining capacity is devoted to the core modules, and the best-effort extension services are removed from scope in reverse order of priority; if the risk remains at the Sprint 7 review, AI 6 and then AI 5 may also be removed with the supervisor’s agreement.

The schedule spans 164 working days (Monday to Friday, excluding the Vietnamese public holidays listed in Section 4.8), from 4 January 2027 to 31 August 2027. The seven phases account for this total as follows: initiation (14 days), planning (13), research and analysis (23), design (14), executing (65), testing and evaluation (21) and closing (14). Because public holidays have been excluded from the count, the only slack in the schedule is the one-day contingency buffer (Task 34), supplemented by the best-effort extensions, whose scope may be reduced.

Assumptions to be confirmed with the faculty and the supervisor. (1) The project window of 1 January to 31 August 2027, with the first working day on 4 January 2027, matches the faculty's official calendar. (2) The Research Ethics Committee's review lead time is compatible with clearance by 16 March 2027 (Task 19) and, at the latest, by 16 April 2027, after which the real-CV fallback applies. (3) The Tet holiday dates follow the official notice (Notice No. 11483/TB-BNV, 9 October 2026). (4) The compensatory day off on Monday 3 May 2027 for 1 May, which falls on a Saturday, lies in Sprint 2; Table 6 already reflects it, with Sprint 2 ending on 5 May 2027 and the contingency buffer (Task 34) reduced to one day. Any difference will be handled by shifting the affected tasks and recorded in the next revision of this plan.

The activities of each phase are as follows. During the initiation phase, the project objectives and scope are defined, the market and comparable platforms are analysed, requirements and resources are identified, and the proposal is revised and finalised. In the planning phase, the research ethics application is prepared and submitted first (Task 8), so that clearance is in place long before any participant or donor is approached; the development methodology is then selected, the product backlog and work breakdown structure are built, the sprint schedule and Gantt chart are drawn up, and the risk and quality plans are prepared. The research and analysis phase comprises the literature review, the preparation of licence-checked public and synthetic datasets, the specification of requirements and use-case models, the benchmarking of embedding models through small prototypes, and the first batch of real CVs. In the design phase, the system architecture, the relational database, the AI pipelines and the interface wireframes are produced. In the executing phase, eight sprints deliver the increments:

Sprint 1: environment set-up, authentication and email verification (UC1-UC5);

Sprint 2: job seeker profile management (UC6, UC11-UC13);

Sprint 3: vacancy posting, administration and feedback (UC8-UC10), with about 2 days of real-CV annotation;

Sprint 4: automated CV analysis, minimum viable version (AI 1);

Sprint 5: baselines and the job matching engine (AI 2);

Sprint 6: explainable scoring, the recommendation interface and development-set labelling (AI 3, UC7);

Sprint 7: core completion (skill normalisation, UC14-UC15, test-set labelling) and similar jobs (AI 4);

Sprint 8: skill-gap analysis and candidate suggestion (AI 5, AI 6), with AI 8, AI 7 and AI 9 as best-effort.

Together, these sprints cover all fifteen use cases and the three core and three committed extension AI functions. The testing and evaluation phase covers the test plan, unit, integration and system testing, performance and security review, the offline evaluation of the AI models, user acceptance testing with ethics clearance, and defect correction. Because every task must satisfy the Definition of Done, automated checks are applied continuously during the sprints, and the formal testing phase then verifies the integrated system. Finally, in the closing phase, the final report is written, the presentation is prepared and delivered at a feedback session, the feedback is incorporated into the final report before its submission, and the project is formally closed. The detailed schedule is given in Table 6, and the corresponding Gantt chart is presented in Appendix A.

Table 6: Project schedule (working days)

| ID | Task name | Duration | Start | Finish | Pred. |
|---|---|---|---|---|---|
| — | Job Recommendation System | 164 days | 01 Jan 2027 | 31 Aug 2027 | — |
| 1 | Initiation phase | 14 days | 04 Jan 2027 | 21 Jan 2027 | — |
| 2 | Define project objectives and scope | 2 days | 04 Jan 2027 | 05 Jan 2027 | — |
| 3 | Analyse the market and similar platforms | 4 days | 06 Jan 2027 | 11 Jan 2027 | 2 |
| 4 | Identify requirements and resources | 3 days | 12 Jan 2027 | 14 Jan 2027 | 3 |
| 5 | Revise and finalise the project proposal | 5 days | 15 Jan 2027 | 21 Jan 2027 | 4 |
| 6 | Revised proposal approved — milestone | 0 days | 21 Jan 2027 | 21 Jan 2027 | 5 |
| 7 | Planning phase | 13 days | 22 Jan 2027 | 16 Feb 2027 | — |
| 8 | Prepare and submit the research ethics application (CV donation, annotation, usability test), including the participant information sheet, consent form, redaction procedure, data protection impact assessment and draft usability questionnaire | 3 days | 22 Jan 2027 | 26 Jan 2027 | 6 |
| 9 | Select the development methodology | 1 day | 27 Jan 2027 | 27 Jan 2027 | 8 |
| 10 | Build the product backlog and work breakdown structure | 3 days | 28 Jan 2027 | 01 Feb 2027 | 9 |
| 11 | Draw up the sprint schedule and Gantt chart | 2 days | 02 Feb 2027 | 03 Feb 2027 | 10 |
| 12 | Prepare the risk management plan | 2 days | 11 Feb 2027 | 12 Feb 2027 | 11 |
| 13 | Plan quality assurance and testing | 2 days | 15 Feb 2027 | 16 Feb 2027 | 12 |
| 14 | Research and analysis phase | 23 days | 17 Feb 2027 | 19 Mar 2027 | — |
| 15 | Review literature on recommender systems, NLP and XAI | 5 days | 17 Feb 2027 | 23 Feb 2027 | 13 |
| 16 | Prepare licence-checked public and synthetic datasets | 5 days | 24 Feb 2027 | 02 Mar 2027 | 15 |
| 17 | Specify requirements and model use cases | 5 days | 03 Mar 2027 | 09 Mar 2027 | 16 |
| 18 | Technical spike: benchmark embedding models, OCR and pgvector; fix hardware | 5 days | 10 Mar 2027 | 16 Mar 2027 | 17 |
| 19 | Real CVs: open recruitment after ethics clearance; train annotators on the consent, redaction and annotation guideline | 3 days | 17 Mar 2027 | 19 Mar 2027 | 18, 8* |
| 20 | Design phase | 14 days | 22 Mar 2027 | 08 Apr 2027 | — |
| 21 | Design the system architecture | 3 days | 22 Mar 2027 | 24 Mar 2027 | 19 |
| 22 | Design the database (ERD) | 3 days | 25 Mar 2027 | 29 Mar 2027 | 21 |
| 23 | Design the AI pipelines | 4 days | 30 Mar 2027 | 02 Apr 2027 | 22 |
| 24 | Design the UI wireframes | 4 days | 05 Apr 2027 | 08 Apr 2027 | 23 |
| 25 | Execution phase: Scrum sprints and contingency | 65 days | 09 Apr 2027 | 13 Jul 2027 | — |
| 26 | Sprint 1: Environment set-up, authentication and email verification (UC1–UC5) | 8 days | 09 Apr 2027 | 21 Apr 2027 | 24 |
| 27 | Sprint 2: Job seeker profile management (UC6, UC11–UC13) | 8 days | 22 Apr 2027 | 05 May 2027 | 26 |
| 28 | Sprint 3: Job posting, administration and feedback (UC8–UC10); includes 2 days of real-CV annotation | 8 days | 06 May 2027 | 17 May 2027 | 27 |
| 29 | Sprint 4: automated CV analysis, minimum viable version (AI 1); uses the 10 validation CVs | 8 days | 18 May 2027 | 27 May 2027 | 28 |
| 30 | Sprint 5: baselines and job matching engine (AI 2) | 8 days | 28 May 2027 | 08 Jun 2027 | 29 |
| 31 | Sprint 6: explainable scoring, recommendation interface, development-set labelling (AI 3, UC7) | 8 days | 09 Jun 2027 | 18 Jun 2027 | 30 |
| 32 | Sprint 7: core completion (skill normalisation, UC14-UC15, test-set labelling) and similar jobs (AI 4) | 8 days | 21 Jun 2027 | 30 Jun 2027 | 31 |
| 33 | Sprint 8: skill-gap analysis and candidate suggestion (AI 5, AI 6); AI 8, AI 7, AI 9 best-effort | 8 days | 01 Jul 2027 | 12 Jul 2027 | 32 |
| 34 | Contingency buffer for slippage | 1 day | 13 Jul 2027 | 13 Jul 2027 | 33 |
| 35 | Testing and evaluation phase | 21 days | 14 Jul 2027 | 11 Aug 2027 | — |
| 36 | Define testing requirements and finalise the test plan | 3 days | 14 Jul 2027 | 16 Jul 2027 | 34 |
| 37 | Unit testing | 3 days | 19 Jul 2027 | 21 Jul 2027 | 36 |
| 38 | Integration and system testing | 3 days | 22 Jul 2027 | 26 Jul 2027 | 37 |
| 39 | Performance measurement and OWASP Top Ten review | 2 days | 27 Jul 2027 | 28 Jul 2027 | 38 |
| 40 | AI model evaluation: offline metrics and ablation | 4 days | 29 Jul 2027 | 03 Aug 2027 | 39 |
| 41 | User acceptance testing, subject to ethics clearance | 4 days | 04 Aug 2027 | 09 Aug 2027 | 40, 8* |
| 42 | Fix defects and refine the system | 2 days | 10 Aug 2027 | 11 Aug 2027 | 41 |
| 43 | Closing phase | 14 days | 12 Aug 2027 | 31 Aug 2027 | — |
| 44 | Write the final report | 7 days | 12 Aug 2027 | 20 Aug 2027 | 42 |
| 45 | Prepare the presentation and demonstration | 2 days | 23 Aug 2027 | 24 Aug 2027 | 44 |
| 46 | Conduct the feedback session | 1 day | 25 Aug 2027 | 25 Aug 2027 | 45 |
| 47 | Incorporate feedback, finalise and submit the report | 4 days | 26 Aug 2027 | 31 Aug 2027 | 46 |
| 48 | Close the project — milestone | 0 days | 31 Aug 2027 | 31 Aug 2027 | 47 |

* Also dependent on Task 8 (ethics clearance).

# 7. References

ACM [Association for Computing Machinery] (2018). ACM Code of Ethics and Professional Conduct. [online] Available at: https://www.acm.org/code-of-ethics [Accessed 21 October 2026].

Al-Otaibi, S.T. and Ykhlef, M. (2012). A survey of job recommender systems. International Journal of Physical Sciences, 7(29), pp.5127-5142.

BCS, The Chartered Institute for IT (2022). BCS Code of Conduct. [online] Available at: https://www.bcs.org/membership-and-registrations/become-a-member/bcs-code-of-conduct/ [Accessed 21 October 2026].

Brooke, J. (1996). SUS: a quick and dirty usability scale. In: P.W. Jordan, B. Thomas, B.A. Weerdmeester and I.L. McClelland, eds. Usability Evaluation in Industry. London: Taylor & Francis, pp.189-194.

Burke, R. (2017). Multisided fairness for recommendation. arXiv preprint arXiv:1707.00093. Available at: https://arxiv.org/abs/1707.00093 [Accessed 21 October 2026].

Chen, J., Xiao, S., Zhang, P., Luo, K., Lian, D. and Liu, Z. (2024). BGE M3-Embedding: multi-lingual, multi-functionality, multi-granularity text embeddings through self-knowledge distillation. arXiv preprint arXiv:2402.03216. Available at: https://arxiv.org/abs/2402.03216 [Accessed 21 October 2026].

Clegg, D. and Barker, R. (1994). Case Method Fast-Track: A RAD Approach. Wokingham: Addison-Wesley.

Cohen, J. (1960). A coefficient of agreement for nominal scales. Educational and Psychological Measurement, 20(1), pp.37-46.

Dastin, J. (2018). Amazon scraps secret AI recruiting tool that showed bias against women. Reuters, 10 October. [Accessed 21 October 2026].

de Ruijt, C. and Bhulai, S. (2021). Job recommender systems: a review. arXiv preprint arXiv:2111.13576. Available at: https://arxiv.org/abs/2111.13576 [Accessed 21 October 2026].

Devlin, J., Chang, M.-W., Lee, K. and Toutanova, K. (2019). BERT: pre-training of deep bidirectional transformers for language understanding. In: Proceedings of the 2019 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies, Volume 1 (Long and Short Papers), Minneapolis, Minnesota, pp.4171–4186. Association for Computational Linguistics. DOI: 10.18653/v1/N19-1423.

DLA Piper (2026). Data protection laws in Vietnam. [online] Available at: https://www.dlapiperdataprotection.com/?c=VN&t=law [Accessed 21 October 2026].

European Commission (2022). ESCO: European Skills, Competences, Qualifications and Occupations. [online] Available at: https://esco.ec.europa.eu [Accessed 21 October 2026].

European Parliament and Council (2016). Regulation (EU) 2016/679 (General Data Protection Regulation). Official Journal of the European Union, L119.

European Parliament and Council (2024). Regulation (EU) 2024/1689 laying down harmonised rules on artificial intelligence (Artificial Intelligence Act). Official Journal of the European Union.

European Parliament and Council (2026). Regulation (EU) 2026/1744 (Digital Omnibus on AI, amending Regulation (EU) 2024/1689). Official Journal of the European Union.

Freire, M.N. and de Castro, L.N. (2021). e-Recruitment recommender systems: a systematic review. Knowledge and Information Systems, 63(1), pp.1-20.

Government of Vietnam (2025). Decree No. 356/2025/ND-CP detailing a number of articles and measures to implement the Law on Personal Data Protection. Hanoi: Government of Vietnam.

Government of Vietnam, Ministry of Home Affairs (2026). Notice No. 11483/TB-BNV of 9 October 2026 on the 2027 Lunar New Year (Tet) and National Day public holiday schedules. Hanoi: Ministry of Home Affairs.

Hevner, A.R., March, S.T., Park, J. and Ram, S. (2004). Design science in information systems research. MIS Quarterly, 28(1), pp.75-105.

ISO/IEC (2011). ISO/IEC 25010:2011 Systems and software engineering - Systems and software Quality Requirements and Evaluation (SQuaRE) - System and software quality models. Geneva: ISO.

Järvelin, K. and Kekäläinen, J. (2002). Cumulated gain-based evaluation of IR techniques. ACM Transactions on Information Systems, 20(4), pp.422-446.

Johnson, J., Douze, M. and Jégou, H. (2021). Billion-scale similarity search with GPUs. IEEE Transactions on Big Data, 7(3), pp.535-547.

Koren, Y., Bell, R. and Volinsky, C. (2009). Matrix factorization techniques for recommender systems. Computer, 42(8), pp.30-37.

Lample, G., Ballesteros, M., Subramanian, S., Kawakami, K. and Dyer, C. (2016). Neural architectures for named entity recognition. In: Proceedings of NAACL-HLT 2016, pp.260-270.

Li, J., Sun, A., Han, J. and Li, C. (2022). A survey on deep learning for named entity recognition. IEEE Transactions on Knowledge and Data Engineering, 34(1), pp.50-70.

LinkedIn (2026a). Job recommendations based on your preferences and profile. [online] Available at: https://www.linkedin.com/help/linkedin/answer/a512279 [Accessed 21 October 2026].

LinkedIn (2026b). Find how you match up with jobs on LinkedIn. [online] Available at: https://www.linkedin.com/help/linkedin/answer/a7120158 [Accessed 21 October 2026].

Lops, P., de Gemmis, M. and Semeraro, G. (2011). Content-based recommender systems: state of the art and trends. In: F. Ricci, L. Rokach, B. Shapira and P.B. Kantor, eds. Recommender Systems Handbook. Boston, MA: Springer, pp.73-105.

Lundberg, S.M. and Lee, S.-I. (2017). A unified approach to interpreting model predictions. In: Advances in Neural Information Processing Systems 30, pp.4765-4774.

Malinowski, J., Keim, T., Wendt, O. and Weitzel, T. (2006). Matching people and jobs: a bilateral recommendation approach. In: Proceedings of the 39th Hawaii International Conference on System Sciences (HICSS’06), Kauai, HI, USA, 4–7 January 2006, vol.6, pp.137c. DOI: 10.1109/HICSS.2006.266.

Malkov, Y.A. and Yashunin, D.A. (2020). Efficient and robust approximate nearest neighbor search using Hierarchical Navigable Small World graphs. IEEE Transactions on Pattern Analysis and Machine Intelligence, 42(4), pp.824–836. DOI: 10.1109/TPAMI.2018.2889473.

Mikolov, T., Chen, K., Corrado, G. and Dean, J. (2013). Efficient estimation of word representations in vector space. arXiv preprint arXiv:1301.3781. Available at: https://arxiv.org/abs/1301.3781 [Accessed 21 October 2026].

National Assembly of Vietnam (2019). Labour Code, Law No. 45/2019/QH14.

National Assembly of Vietnam (2025a). Law on Personal Data Protection, Law No. 91/2025/QH15, 26 June 2025.

National Assembly of Vietnam (2025b). Law on Artificial Intelligence, Law No. 134/2025/QH15.

National Assembly of Vietnam (2025c). Law on Cybersecurity, Law No. 116/2025/QH15.

Nguyen, D.Q. and Nguyen, A.T. (2020). PhoBERT: pre-trained language models for Vietnamese. In: Findings of the Association for Computational Linguistics: EMNLP 2020, pp.1037-1042.

OWASP Foundation (2021). OWASP Top Ten. [online] Available at: https://owasp.org/Top10/ [Accessed 21 October 2026].

Palinkas, L.A., Horwitz, S.M., Green, C.A., Wisdom, J.P., Duan, N. and Hoagwood, K. (2015). Purposeful sampling for qualitative data collection and analysis in mixed method implementation research. Administration and Policy in Mental Health and Mental Health Services Research, 42(5), pp.533–544. DOI: 10.1007/s10488-013-0528-y.

Prime Minister of Vietnam (2026). Decision No. 33/2026/QD-TTg on the list of high-risk artificial intelligence systems. Hanoi: Government of Vietnam.

Raghavan, M., Barocas, S., Kleinberg, J. and Levy, K. (2020). Mitigating bias in algorithmic hiring: evaluating claims and practices. In: Proceedings of the 2020 Conference on Fairness, Accountability, and Transparency, pp.469-481.

Reimers, N. and Gurevych, I. (2019). Sentence-BERT: sentence embeddings using siamese BERT-networks. In: Proceedings of EMNLP-IJCNLP 2019, pp.3982-3992.

Ribeiro, M.T., Singh, S. and Guestrin, C. (2016). Why should I trust you?: explaining the predictions of any classifier. In: Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, pp.1135-1144.

Ricci, F., Rokach, L. and Shapira, B. (eds.) (2022). Recommender Systems Handbook. 3rd ed. New York, NY: Springer.

Robertson, S. and Zaragoza, H. (2009). The probabilistic relevance framework: BM25 and beyond. Foundations and Trends in Information Retrieval, 3(4), pp.333-389.

Sarwar, B., Karypis, G., Konstan, J. and Riedl, J. (2001). Item-based collaborative filtering recommendation algorithms. In: Proceedings of the 10th International Conference on World Wide Web, pp.285-295.

Schwaber, K. and Sutherland, J. (2020). The Scrum Guide. [online] Available at: https://scrumguides.org [Accessed 21 October 2026].

Siting, Z., Wenxing, H., Ning, Z. and Fan, Y. (2012). Job recommender systems: a survey. In: Proceedings of the 7th International Conference on Computer Science & Education (ICCSE), Melbourne, Australia, 14–17 July 2012, pp.920–924.

Smith, R. (2007). An overview of the Tesseract OCR engine. In: Proceedings of the Ninth International Conference on Document Analysis and Recognition (ICDAR), pp.629-633.

Smucker, M.D., Allan, J. and Carterette, B. (2007). A comparison of statistical significance tests for information retrieval evaluation. In: Proceedings of the 16th ACM Conference on Information and Knowledge Management (CIKM), pp.623-632.

Sommerville, I. (2016). Software Engineering. 10th ed. Harlow: Pearson.

Thakur, N., Reimers, N., Rücklé, A., Srivastava, A. and Gurevych, I. (2021). BEIR: a heterogeneous benchmark for zero-shot evaluation of information retrieval models. In: Proceedings of the Neural Information Processing Systems Track on Datasets and Benchmarks 1 (NeurIPS Datasets and Benchmarks 2021). arXiv:2104.08663. Available at: https://arxiv.org/abs/2104.08663 [Accessed 21 October 2026].

Tintarev, N. and Masthoff, J. (2015). Explaining recommendations: design and evaluation. In: F. Ricci, L. Rokach and B. Shapira, eds. Recommender Systems Handbook. 2nd ed. Boston, MA: Springer, pp.353-382.

TopCV (2026). TopCV Vietnam. [online] Available at: https://www.topcv.vn/ [Accessed 21 October 2026].

UK Parliament (2010). Equality Act 2010. London: The Stationery Office.

UK Parliament (2018). Data Protection Act 2018. London: The Stationery Office.

Vidros, S., Kolias, C., Kambourakis, G. and Akoglu, L. (2017). Automatic detection of online recruitment frauds: characteristics, methods, and a public dataset. Future Internet, 9(1), article 6.

VietnamWorks (2026). What is 'AI Candidates Recommendation'? [online] Available at: https://faq.vietnamworks.com/employers-en/new-updated-features/candidates-recommendation [Accessed 21 October 2026].

Vu, T., Nguyen, D.Q., Nguyen, D.Q., Dras, M. and Johnson, M. (2018). VnCoreNLP: a Vietnamese natural language processing toolkit. In: Proceedings of NAACL-HLT 2018: Demonstrations, pp.56-60.

Wang, L., Yang, N., Huang, X., Yang, L., Majumder, R. and Wei, F. (2024). Multilingual E5 text embeddings: a technical report. arXiv preprint arXiv:2402.05672. Available at: https://arxiv.org/abs/2402.05672 [Accessed 21 October 2026].

Zhang, Y. and Chen, X. (2020). Explainable recommendation: a survey and new perspectives. Foundations and Trends in Information Retrieval, 14(1), pp.1-101.

# 8. Appendix

## 8.1. Appendix A: Project schedule (Gantt chart)

Figures 4-10 present the Gantt chart for the project, one figure per phase, derived from the 164-working-day schedule summarised in Table 6 (Section 6). Bars represent working-day durations, phase summaries are shown in bold, milestones are shown as short bars; the Vietnamese public holidays (New Year's Day, the Tet break, Hung Kings' Commemoration Day, Reunification Day and the compensatory day for Labour Day) are excluded from the working-day count through the project calendar. The chart runs from 1 January 2027 (project start; first working day 4 January 2027) to 31 August 2027 (project closure), covering all seven phases of the project.

8.1.1. Initiation phase

Figure 4: Gantt chart — Initiation phase

8.1.2. Planning phase

Figure 5: Gantt chart — Planning phase

8.1.3. Research and analysis phase

Figure 6: Gantt chart — Research and analysis phase

8.1.4. Design phase

Figure 7: Gantt chart — Design phase

8.1.5. Execution phase: Scrum sprints and contingency

Figure 8: Gantt chart — Execution phase

8.1.6. Testing and evaluation phase

Figure 9: Gantt chart — Testing and evaluation phase

8.1.7. Closing phase

Figure 10: Gantt chart — Closing phase

## 8.2. Appendix B: Risk register

Likelihood (L) and impact (I) are rated Low, Medium or High. The register will be reviewed at every sprint review.

Table 7: Risk register

| ID | Risk | L | I | Mitigation |
|---|---|---|---|---|
| R1 | Insufficient or low-quality data for CV extraction and matching | M | H | Combine public datasets, donated real CVs and synthetic generation; start data work in the research phase; keep the project skill dictionary as the guaranteed taxonomy layer. |
| R2 | Low NER accuracy on diverse CV layouts and Vietnamese diacritics | H | M | Hybrid rule-based and transformer approach; user confirmation of extracted fields; fall back to manual entry; report honestly if the real-CV target is missed. |
| R3 | Biased or unfair recommendations | M | H | Exclude protected attributes and proxies; audit on synthetic cohorts; keep scoring weights transparent. |
| R4 | Scope creep from the nine AI functions | H | M | MoSCoW prioritisation; AI 7–AI 9 best-effort and removed first; if a core module is at risk at the Sprint 7 review, AI 6 and then AI 5 may also be removed with the supervisor’s agreement; AI 4 and the core modules are protected. |
| R5 | Schedule slippage caused by illness, workload or technical difficulty (notably Sprints 4-6) | M | M | Short sprints; work moved in advance into Sprint 7; regular supervisor reviews; one-day buffer and extension capacity. |
| R6 | Privacy breach or mishandling of personal data | L | H | Anonymised or synthetic data; redaction of donated CVs; encryption; role-based access; compliance checklist. |
| R7 | Delay in ethics clearance or difficulty recruiting participants | M | M | Submit the application first (Task 8); real-CV collection postponed and work continues on public and synthetic data (clearance after 16 April 2027 triggers the real-CV fallback); expert heuristic evaluation as fallback for usability testing. |
| R8 | Limited computing resources for model training and inference | M | M | Use compact pre-trained models and CPU-friendly indexing; use cloud credits if required. |
| R9 | Unavailability or cost of external LLM services (AI 7) | M | L | Template-based fallback or an open-source local model; AI 7 is best-effort. |
| R10 | Loss of source code or documents | L | H | Git remote repository, scheduled backups and cloud storage. |
| R11 | Poor coverage of Vietnamese skill labels in ESCO | M | M | Quantify coverage in the research phase; project skill dictionary is the baseline; ESCO alignment is optional. |
| R12 | Performance target (response time for 10,000 vacancies) not met | L | M | Pre-compute vacancy embeddings; retrieve a shortlist by vector search and re-rank and explain only the top results; evaluate an approximate index. |
| R13 | Licensing restrictions or personal data in public datasets | M | H | Use only datasets whose licences permit research use; record them in a licence register; anonymise before annotation; prefer synthetic data until ethics clearance. |
| R14 | Malicious or malformed CV uploads, including hidden text intended to manipulate extraction | M | M | File validation and scanning; treat extracted text as data; user confirmation before any extracted field is used. |
| R15 | Too few real CVs, or unrepresentative donors, to give a reliable test set | M | H | Target test set of 25 real CVs with bootstrap confidence intervals; contingency minimum of 15, with validation moved to public and synthetic data; recruitment through final-year student groups, alumni mailing lists and the student's own contacts, widened to further cohorts if the 29 April 2027 checkpoint is missed; below 15, the fallback of Section 4.3.2 applies and the F1 target is reported as non-confirmatory. |
| R16 | Low inter-annotator agreement or unavailability of the second annotator | M | M | Calibration round on 40 pairs and written guidelines; recruit a reserve annotator and cap the pool at about 750 pairs; report kappa and the resulting limitation. |

## 8.3. Appendix C: Evaluation plan for the AI modules

Table 8: Evaluation plan for the AI modules

| Module | Dataset / participants | Metrics | Target |
|---|---|---|---|
| AI 1: CV analysis | Locked test set of 25 real CVs (never used for training or tuning); 10 real validation CVs (contingency: test-set minimum 15 and validation on public and synthetic data, Section 4.3.2); public and synthetic data reported separately; leave-template-out splits for synthetic data | Precision, recall and micro-F1 per entity type, reported separately for Vietnamese and English, digital and scanned, real and synthetic CVs, with 95% bootstrap intervals; inter-annotator agreement on at least 12 CVs | Micro-F1 at least 0.80 on real test CVs |
| AI 2: Job recommendation | About 1,500 real vacancies; 30 queries (10 development, 20 test); pooled relevance labels from two annotators (graded 0-3), not derived from the system's own skill-overlap score | Precision@K, Recall@K, NDCG@10; comparison with TF-IDF, BM25, off-the-shelf multilingual embeddings and BM25-embedding fusion, plus ablation variants; paired bootstrap confidence interval and significance test; quadratic-weighted kappa | NDCG@10: at least 5% relative improvement over the strongest baseline and at least 10% over BM25 |
| AI 3: Match score and explanation | Same as AI 2, plus user study | Score-relevance correlation; user-rated clarity and trust (Likert scale) | Mean clarity rating at least 4 of 5 |
| AI 4: Similar-job suggestions | 20 seed vacancies drawn from the project vacancy set | Top-5 suggestions for each seed vacancy, judged relevant or not by the student | Five ranked suggestions are returned for every seed vacancy; judged relevance is reported, with no fixed accuracy target |
| AI 5: Skill-gap analysis | 10 (profile, vacancy) pairs checked manually by the student | Missing-skills list for each pair, compared with the manual check | The missing-skills lists agree with the manual check; any disagreements are inspected and reported |
| AI 6: Candidate suggestions | Synthetic candidate profiles and profiles whose owners consented to employer visibility (Section 5.3) | Ranked candidate list returned for a sample vacancy | A ranked list is returned and no non-consented profile is exposed |
| Whole system | User acceptance test with 15-20 participants | System Usability Scale with 95% confidence interval; task completion rate on a list of five tasks fixed in the test plan (Task 36) | Mean SUS ≥ 70 |
| Performance | 10,000 vacancies (real postings plus perturbed copies) on the hardware specified in Task 18 | Median and 95th-percentile response time for ranking | Median below 2 s for one user and for 10 concurrent users |
| Fairness check | Synthetic profiles that differ only in protected attributes and proxy cues | Difference in recommendation quality between groups | Difference below a tolerance fixed with the supervisor before the experiment |
| AI 7 (if implemented) | Sample vacancies: draft descriptions and auto-tags checked by the student against the original postings | Proportion of auto-tags judged correct; employer-rated usefulness of draft descriptions (Likert scale) | Reported without a fixed target; drafts remain editable by the employer (Section 5.3) |
| AI 8 (if implemented) | Feedback submitted during user acceptance testing (UC10), labelled by the student | Precision, recall and F1 per sentiment class (positive, negative, neutral) | Reported without a fixed target |
| AI 9 (if implemented) | English EMSCAD corpus only | Precision, recall, F1 for the fraudulent class | Reported without a fixed target; no claim for Vietnamese |
