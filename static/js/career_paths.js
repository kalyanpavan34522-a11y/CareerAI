(() => {
    "use strict";

    const ROLE_GROUPS = [
        { label: "Technology & IT", roles: [
            { name: "Software Developer", description: "Build, test and maintain software applications.", skills: ["Programming fundamentals", "Data structures", "Problem solving", "Git", "SQL", "Software testing", "Team collaboration"] },
            { name: "Web Developer", description: "Create accessible, responsive websites and web experiences.", skills: ["HTML", "CSS", "JavaScript", "Responsive design", "Git", "Accessibility", "Browser debugging"] },
            { name: "Front-End Developer", description: "Build the user-facing parts of web applications.", skills: ["HTML", "CSS", "JavaScript", "React", "Responsive design", "Accessibility", "API integration"] },
            { name: "Back-End Developer", description: "Develop server-side applications, APIs and data services.", skills: ["Python", "SQL", "API design", "Authentication", "Git", "Server fundamentals", "Testing"] },
            { name: "Full Stack Developer", description: "Work across front-end, back-end and application data.", skills: ["HTML", "CSS", "JavaScript", "React", "Python", "SQL", "API integration", "Git"] },
            { name: "Python Developer", description: "Build scripts, services and applications using Python.", skills: ["Python", "Programming fundamentals", "Object-oriented programming", "SQL", "Git", "API development", "Testing"] },
            { name: "Java Developer", description: "Create Java applications and services.", skills: ["Java", "Object-oriented programming", "SQL", "Data structures", "Spring Boot", "Git", "Unit testing"] },
            { name: "Data Analyst", description: "Turn data into clear findings that support decisions.", skills: ["Excel", "SQL", "Statistics", "Data cleaning", "Power BI", "Data visualization", "Communication"] },
            { name: "Data Scientist", description: "Explore data and build statistical or predictive models.", skills: ["Python", "Statistics", "Pandas", "Data visualization", "Machine learning", "SQL", "Research"] },
            { name: "AI / Machine Learning Associate", description: "Support the development and evaluation of AI and ML solutions.", skills: ["Python", "Statistics", "Machine learning", "Data preparation", "Linear algebra", "Model evaluation", "Responsible AI"] },
            { name: "Cybersecurity Analyst", description: "Help monitor systems, assess risks and improve security.", skills: ["Networking fundamentals", "Operating systems", "Security fundamentals", "Log analysis", "Risk awareness", "Incident documentation", "Communication"] },
            { name: "Cloud Support Associate", description: "Help operate and troubleshoot cloud-hosted services.", skills: ["Networking fundamentals", "Linux basics", "Cloud fundamentals", "Identity and access", "Troubleshooting", "Scripting", "Documentation"] },
            { name: "IT Support Specialist", description: "Resolve user, device, application and connectivity issues.", skills: ["Computer hardware", "Operating systems", "Networking fundamentals", "Troubleshooting", "Customer service", "Documentation", "Cybersecurity basics"] },
            { name: "Software QA Tester", description: "Check software quality and report reproducible defects.", skills: ["Manual testing", "Test case design", "Bug reporting", "Attention to detail", "API testing", "SQL", "Agile basics"] },
            { name: "UI / UX Designer", description: "Research user needs and design clear digital experiences.", skills: ["User research", "Wireframing", "Figma", "Prototyping", "Visual design", "Usability testing", "Accessibility"] }
        ]},
        { label: "Business & Management", roles: [
            { name: "Business Analyst", description: "Understand business needs and translate them into improvements.", skills: ["Requirement gathering", "Business communication", "Excel", "Data analysis", "Process mapping", "Presentation", "Problem solving"] },
            { name: "Business Development Executive", description: "Identify opportunities and build professional relationships.", skills: ["Communication", "Market research", "Negotiation", "Presentation", "CRM tools", "Lead qualification", "Follow-up"] },
            { name: "Marketing Executive", description: "Plan and evaluate campaigns for products or services.", skills: ["Marketing fundamentals", "Market research", "Content writing", "Campaign planning", "Analytics", "Communication", "Presentation"] },
            { name: "Digital Marketing Specialist", description: "Use digital channels to reach and engage an audience.", skills: ["SEO", "Social media", "Content marketing", "Google Analytics", "Email marketing", "Campaign reporting", "Copywriting"] },
            { name: "Human Resources Executive", description: "Support recruitment, employee records and people operations.", skills: ["Recruitment", "Communication", "Interview coordination", "HR documentation", "Excel", "Confidentiality", "Conflict resolution"] },
            { name: "Operations Executive", description: "Coordinate daily processes and improve operational efficiency.", skills: ["Process coordination", "Excel", "Planning", "Documentation", "Problem solving", "Communication", "Data tracking"] },
            { name: "Project Coordinator", description: "Help teams organize tasks, timelines and project updates.", skills: ["Project planning", "Time management", "Communication", "Excel", "Risk tracking", "Documentation", "Team coordination"] },
            { name: "Sales Executive", description: "Understand customer needs and explain suitable products or services.", skills: ["Communication", "Product knowledge", "Customer relationship management", "Negotiation", "Presentation", "Lead tracking", "Listening"] },
            { name: "Entrepreneur / Business Owner", description: "Explore, plan and develop a small business or venture.", skills: ["Business planning", "Market research", "Financial literacy", "Marketing", "Customer discovery", "Communication", "Problem solving"] },
            { name: "Market Research Analyst", description: "Collect and interpret information about customers and markets.", skills: ["Research methods", "Survey design", "Excel", "Statistics", "Data interpretation", "Report writing", "Presentation"] },
            { name: "Product Associate", description: "Support product research, prioritization and cross-team delivery.", skills: ["User research", "Product documentation", "Data analysis", "Communication", "Problem solving", "Prioritization", "Agile basics"] },
            { name: "Customer Support Representative", description: "Help customers resolve product and service questions.", skills: ["Customer service", "Active listening", "Communication", "Problem solving", "Product knowledge", "Documentation", "Ticket management"] },
            { name: "Supply Chain Assistant", description: "Support the movement, tracking and coordination of goods.", skills: ["Inventory tracking", "Excel", "Logistics fundamentals", "Documentation", "Planning", "Communication", "Problem solving"] },
            { name: "Procurement Assistant", description: "Support purchasing records, supplier communication and comparisons.", skills: ["Vendor coordination", "Excel", "Purchase documentation", "Negotiation", "Attention to detail", "Communication", "Record keeping"] }
        ]},
        { label: "Commerce, Finance & Banking", roles: [
            { name: "Accountant", description: "Maintain financial records and support accurate reporting.", skills: ["Accounting principles", "Bookkeeping", "Excel", "Reconciliation", "Tax basics", "Attention to detail", "Financial reporting"] },
            { name: "Audit Associate", description: "Assist with audit evidence, checks and documentation.", skills: ["Accounting principles", "Audit procedures", "Excel", "Documentation", "Analytical thinking", "Attention to detail", "Professional ethics"] },
            { name: "Banking Associate", description: "Support banking operations and customer service.", skills: ["Banking fundamentals", "Financial literacy", "Customer service", "Communication", "Excel", "KYC documentation", "Attention to detail"] },
            { name: "Financial Analyst", description: "Organize financial information and prepare business analysis.", skills: ["Financial statements", "Excel", "Accounting principles", "Financial analysis", "Statistics", "Presentation", "Attention to detail"] },
            { name: "Tax Assistant", description: "Support tax records, calculations and filing documentation.", skills: ["Tax fundamentals", "Accounting principles", "Excel", "Documentation", "Numerical accuracy", "Research", "Confidentiality"] },
            { name: "Accounts Payable / Receivable Associate", description: "Track invoices, payments and account balances.", skills: ["Bookkeeping", "Invoice processing", "Excel", "Reconciliation", "ERP basics", "Communication", "Attention to detail"] },
            { name: "Insurance Operations Associate", description: "Support policy administration, records and customer queries.", skills: ["Insurance fundamentals", "Documentation", "Customer service", "Excel", "Communication", "Data accuracy", "Problem solving"] }
        ]},
        { label: "Arts, Media & Communication", roles: [
            { name: "Content Writer", description: "Create clear, accurate content for readers and audiences.", skills: ["Writing", "Grammar", "Research", "Editing", "Storytelling", "SEO basics", "Time management"] },
            { name: "Journalist", description: "Research, verify and communicate news and public-interest stories.", skills: ["News writing", "Interviewing", "Fact checking", "Research", "Media ethics", "Communication", "Editing"] },
            { name: "Graphic Designer", description: "Create visual assets for communication and brand identity.", skills: ["Visual design", "Typography", "Color theory", "Layout", "Canva or Adobe tools", "Creative thinking", "Portfolio development"] },
            { name: "Social Media Manager", description: "Plan social content and monitor audience engagement.", skills: ["Social media", "Content planning", "Copywriting", "Analytics", "Community management", "Visual storytelling", "Communication"] },
            { name: "Public Relations Executive", description: "Support communication between an organization and its audiences.", skills: ["Writing", "Media relations", "Communication", "Research", "Event coordination", "Presentation", "Crisis communication basics"] },
            { name: "Video Editor", description: "Edit video content for clarity, pacing and audience engagement.", skills: ["Video editing", "Storyboarding", "Audio basics", "Visual storytelling", "File management", "Time management", "Creative thinking"] },
            { name: "Translator / Language Specialist", description: "Communicate meaning accurately across languages and contexts.", skills: ["Language proficiency", "Writing", "Editing", "Cultural awareness", "Research", "Attention to detail", "Confidentiality"] },
            { name: "Event Coordinator", description: "Organize schedules, vendors and event logistics.", skills: ["Event planning", "Budget tracking", "Vendor coordination", "Communication", "Time management", "Problem solving", "Documentation"] }
        ]},
        { label: "Education, Social & Public Service", roles: [
            { name: "School Teacher", description: "Plan lessons, explain concepts and assess student learning.", skills: ["Subject knowledge", "Lesson planning", "Classroom communication", "Assessment", "Patience", "Digital literacy", "Inclusive teaching"] },
            { name: "Academic Tutor", description: "Provide focused learning support to individual or small groups.", skills: ["Subject knowledge", "Concept explanation", "Listening", "Lesson planning", "Feedback", "Patience", "Communication"] },
            { name: "Research Assistant", description: "Support academic or applied research projects.", skills: ["Research methods", "Literature review", "Data collection", "Data analysis", "Academic writing", "Documentation", "Ethics"] },
            { name: "Social Work Assistant", description: "Support community programs and connect people with services.", skills: ["Communication", "Active listening", "Community engagement", "Case documentation", "Empathy", "Confidentiality", "Problem solving"] },
            { name: "Civil Services Aspirant", description: "Build foundations for public-service examinations and civic knowledge.", skills: ["Reading comprehension", "Current affairs", "General knowledge", "Analytical reasoning", "Essay writing", "Time management", "Structured revision"] },
            { name: "Legal Assistant", description: "Support legal research, case files and professional documentation.", skills: ["Legal research", "Document drafting", "Reading comprehension", "Attention to detail", "Confidentiality", "Organization", "Communication"] }
        ]},
        { label: "Science, Healthcare Support & Other Services", roles: [
            { name: "Laboratory Assistant", description: "Support safe, accurate laboratory preparation and records.", skills: ["Laboratory safety", "Measurement", "Basic science", "Record keeping", "Observation", "Equipment handling", "Quality procedures"] },
            { name: "Clinical Research Coordinator", description: "Help coordinate research visits, records and study documentation.", skills: ["Research documentation", "Data accuracy", "Communication", "Scheduling", "Ethics awareness", "Confidentiality", "Attention to detail"] },
            { name: "Healthcare Administration Assistant", description: "Support appointments, records and non-clinical service operations.", skills: ["Record management", "Scheduling", "Communication", "Customer service", "Data privacy", "Excel", "Attention to detail"] },
            { name: "Hospitality Operations Associate", description: "Support guest services and day-to-day hospitality operations.", skills: ["Customer service", "Communication", "Service coordination", "Teamwork", "Problem solving", "Time management", "Professional etiquette"] },
            { name: "Travel Consultant", description: "Help customers research and organize travel arrangements.", skills: ["Customer service", "Destination knowledge", "Itinerary planning", "Communication", "Booking systems", "Problem solving", "Documentation"] },
            { name: "Agriculture Extension Assistant", description: "Support farmer education and the sharing of practical agriculture information.", skills: ["Agriculture fundamentals", "Communication", "Field data collection", "Community engagement", "Observation", "Record keeping", "Problem solving"] },
            { name: "Food Quality Assistant", description: "Support food quality checks, hygiene and process documentation.", skills: ["Food safety", "Quality checks", "Record keeping", "Observation", "Basic science", "Hygiene practices", "Attention to detail"] }
        ]}
    ];

    const DEGREE_PROFILES = {
        "BA": { label: "Bachelor of Arts (BA)", skills: ["Writing", "Research methods", "Communication", "Critical thinking", "Presentation", "Digital literacy", "Reading comprehension"], suggestions: ["Content Writer", "Journalist", "School Teacher", "Public Relations Executive", "Social Work Assistant", "Human Resources Executive"] },
        "BSc": { label: "Bachelor of Science (BSc)", skills: ["Scientific reasoning", "Research methods", "Statistics", "Data collection", "Data analysis", "Laboratory safety", "Technical writing"], suggestions: ["Data Analyst", "Research Assistant", "Laboratory Assistant", "Clinical Research Coordinator", "Food Quality Assistant", "School Teacher"] },
        "BCom": { label: "Bachelor of Commerce (BCom)", skills: ["Accounting principles", "Financial literacy", "Excel", "Business communication", "Tax fundamentals", "Numerical accuracy", "Economics basics"], suggestions: ["Accountant", "Audit Associate", "Banking Associate", "Financial Analyst", "Tax Assistant", "Insurance Operations Associate"] },
        "BBA": { label: "Bachelor of Business Administration (BBA)", skills: ["Business fundamentals", "Communication", "Marketing fundamentals", "Financial literacy", "Management", "Excel", "Presentation"], suggestions: ["Business Analyst", "Marketing Executive", "Human Resources Executive", "Operations Executive", "Project Coordinator", "Sales Executive"] },
        "BCA": { label: "Bachelor of Computer Applications (BCA)", skills: ["Programming fundamentals", "Data structures", "SQL", "Web fundamentals", "Problem solving", "Git", "Software testing"], suggestions: ["Software Developer", "Web Developer", "Python Developer", "Data Analyst", "Software QA Tester", "IT Support Specialist"] },
        "BE_BTECH": { label: "B.E. / B.Tech", skills: ["Technical fundamentals", "Problem solving", "Project work", "Data analysis", "Communication", "Team collaboration", "Documentation"], suggestions: ["Software Developer", "Data Analyst", "Business Analyst", "Project Coordinator", "Cloud Support Associate", "Cybersecurity Analyst"] },
        "BDES": { label: "Bachelor of Design (B.Des)", skills: ["Visual design", "User research", "Typography", "Prototyping", "Creative thinking", "Presentation", "Portfolio development"], suggestions: ["UI / UX Designer", "Graphic Designer", "Video Editor", "Social Media Manager", "Product Associate"] },
        "BED": { label: "Bachelor of Education (B.Ed)", skills: ["Lesson planning", "Subject knowledge", "Classroom communication", "Assessment", "Inclusive teaching", "Digital literacy", "Patience"], suggestions: ["School Teacher", "Academic Tutor", "Research Assistant", "Content Writer"] },
        "BSW": { label: "Bachelor of Social Work (BSW)", skills: ["Active listening", "Community engagement", "Communication", "Case documentation", "Empathy", "Confidentiality", "Research methods"], suggestions: ["Social Work Assistant", "Human Resources Executive", "School Teacher", "Research Assistant"] },
        "BPHARM": { label: "Bachelor of Pharmacy (B.Pharm)", skills: ["Basic science", "Laboratory safety", "Quality procedures", "Record keeping", "Research documentation", "Data accuracy", "Communication"], suggestions: ["Laboratory Assistant", "Food Quality Assistant", "Clinical Research Coordinator", "Healthcare Administration Assistant"] },
        "NURSING": { label: "BSc Nursing / Nursing", skills: ["Basic science", "Record keeping", "Communication", "Patient confidentiality", "Observation", "Teamwork", "Time management"], suggestions: ["Healthcare Administration Assistant", "Clinical Research Coordinator", "Research Assistant"] },
        "BHM": { label: "Bachelor of Hotel Management (BHM)", skills: ["Customer service", "Communication", "Service coordination", "Professional etiquette", "Teamwork", "Time management", "Problem solving"], suggestions: ["Hospitality Operations Associate", "Travel Consultant", "Event Coordinator", "Sales Executive"] },
        "LLB": { label: "Bachelor of Laws (LLB)", skills: ["Legal research", "Reading comprehension", "Writing", "Critical thinking", "Document drafting", "Communication", "Professional ethics"], suggestions: ["Legal Assistant", "Journalist", "Public Relations Executive", "Civil Services Aspirant"] },
        "BAG": { label: "Bachelor of Agriculture", skills: ["Agriculture fundamentals", "Field data collection", "Scientific reasoning", "Communication", "Observation", "Research methods", "Record keeping"], suggestions: ["Agriculture Extension Assistant", "Research Assistant", "Food Quality Assistant"] },
        "MBA": { label: "Master of Business Administration (MBA)", skills: ["Strategic planning", "Business communication", "Financial literacy", "Marketing fundamentals", "Data analysis", "Leadership", "Project planning"], suggestions: ["Business Analyst", "Product Associate", "Marketing Executive", "Human Resources Executive", "Operations Executive", "Project Coordinator"] },
        "MCOM": { label: "Master of Commerce (M.Com)", skills: ["Accounting principles", "Financial analysis", "Tax fundamentals", "Excel", "Financial reporting", "Research methods", "Audit procedures"], suggestions: ["Accountant", "Audit Associate", "Financial Analyst", "Tax Assistant", "Banking Associate"] },
        "MSC": { label: "Master of Science (M.Sc)", skills: ["Scientific reasoning", "Research methods", "Statistics", "Data analysis", "Technical writing", "Laboratory safety", "Project work"], suggestions: ["Research Assistant", "Data Analyst", "Laboratory Assistant", "Clinical Research Coordinator"] },
        "MCA": { label: "Master of Computer Applications (MCA)", skills: ["Programming fundamentals", "Data structures", "SQL", "Software engineering", "Web fundamentals", "API integration", "Git"], suggestions: ["Software Developer", "Web Developer", "Back-End Developer", "Data Analyst", "Software QA Tester"] },
        "BARCH": { label: "Bachelor of Architecture (B.Arch)", skills: ["Visual design", "Spatial planning", "CAD tools", "Technical drawing", "Project documentation", "Presentation", "Problem solving"], suggestions: ["Graphic Designer", "UI / UX Designer", "Project Coordinator", "Product Associate"] },
        "DIPLOMA": { label: "Diploma / Polytechnic", skills: ["Technical fundamentals", "Practical problem solving", "Documentation", "Communication", "Digital literacy", "Teamwork", "Safety awareness"], suggestions: ["IT Support Specialist", "Laboratory Assistant", "Operations Executive", "Quality Assistant", "Project Coordinator"] },
        "PUC": { label: "PUC / Class 12 / Higher Secondary", skills: ["Communication", "Digital literacy", "Basic numeracy", "Research", "Time management", "Teamwork", "Problem solving"], suggestions: ["Sales Executive", "Customer Support", "Event Coordinator", "Travel Consultant", "Academic Tutor"] },
        "OTHER": { label: "Other / Not listed", skills: ["Communication", "Digital literacy", "Problem solving", "Research", "Time management", "Teamwork", "Presentation"], suggestions: ["Business Analyst", "Content Writer", "Sales Executive", "Project Coordinator", "Customer Support"] }
    };

    const RESOURCES = {
        "python": ["Python Official Tutorial", "https://docs.python.org/3/tutorial/"],
        "java": ["Java Learning", "https://dev.java/learn/"],
        "html": ["MDN HTML Guide", "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Structuring_content"],
        "css": ["MDN CSS Guide", "https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Styling_basics"],
        "javascript": ["MDN JavaScript Guide", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide"],
        "sql": ["SQL Tutorial", "https://www.w3schools.com/sql/"],
        "excel": ["Microsoft Excel Help", "https://support.microsoft.com/en-us/excel"],
        "statistics": ["Khan Academy Statistics", "https://www.khanacademy.org/math/statistics-probability"],
        "powerbi": ["Microsoft Power BI Training", "https://learn.microsoft.com/en-us/training/powerplatform/power-bi"],
        "writing": ["Purdue Online Writing Lab", "https://owl.purdue.edu/owl/"],
        "researchmethods": ["OpenLearn Research Skills", "https://www.open.edu/openlearn/education-development/research-methods"],
        "seo": ["Google Search Central", "https://developers.google.com/search/docs"],
        "marketingfundamentals": ["Google Skillshop", "https://skillshop.withgoogle.com/"],
        "socialmedia": ["Meta Blueprint", "https://www.facebook.com/business/learn"],
        "figma": ["Figma Help Center", "https://help.figma.com/"],
        "userresearch": ["Interaction Design Foundation", "https://www.interaction-design.org/literature"],
        "projectplanning": ["PMI Learning", "https://www.pmi.org/learning"],
        "businesscommunication": ["Purdue Business Writing", "https://owl.purdue.edu/owl/subject_specific_writing/professional_technical_writing/index.html"],
        "accountingprinciples": ["AccountingCoach", "https://www.accountingcoach.com/"],
        "financialliteracy": ["Khan Academy Financial Literacy", "https://www.khanacademy.org/college-careers-more/personal-finance"],
        "cybersecuritybasics": ["Cisco Networking Academy", "https://www.netacad.com/"],
        "networkingfundamentals": ["Cisco Networking Academy", "https://www.netacad.com/"],
        "machinelearning": ["Google Machine Learning Crash Course", "https://developers.google.com/machine-learning/crash-course"],
        "datavisualization": ["Microsoft Learn: Power BI", "https://learn.microsoft.com/en-us/training/powerplatform/power-bi"],
        "graphicdesign": ["Canva Design School", "https://www.canva.com/designschool/"],
        "customerrelationshipmanagement": ["HubSpot Academy", "https://academy.hubspot.com/"],
        "legalresearch": ["Cornell Legal Information Institute", "https://www.law.cornell.edu/"],
        "lessonplanning": ["OpenLearn Education", "https://www.open.edu/openlearn/education-development"],
        "food safety": ["WHO Food Safety", "https://www.who.int/health-topics/food-safety"],
        "food safety": ["WHO Food Safety", "https://www.who.int/health-topics/food-safety"]
    };

    const ALIASES = {
        "js": "javascript", "jscript": "javascript", "html5": "html", "css3": "css",
        "msexcel": "excel", "microsoftexcel": "excel", "spreadsheet": "excel", "spreadsheets": "excel",
        "powerbi": "power bi", "mspowerbi": "power bi", "msword": "document writing",
        "oop": "object oriented programming", "oops": "object oriented programming",
        "ml": "machine learning", "ai": "responsible ai",
        "seo basics": "seo", "social media marketing": "social media",
        "customer relationship management": "customer relationship management",
        "crm": "customer relationship management", "public speaking": "presentation",
        "communication skills": "communication", "critical thinking skills": "critical thinking",
        "data analytics": "data analysis", "data visualisation": "data visualization",
        "ms office": "digital literacy", "microsoft office": "digital literacy",
        "research": "research methods", "team work": "teamwork", "powerpoint": "presentation",
        "microsoft powerpoint": "presentation", "excel formulas": "excel", "ms excel": "excel",
        "data entry": "data accuracy", "basic accounting": "accounting principles",
        "social media management": "social media", "market research": "market research",
        "problem solving skills": "problem solving"
    };

    const normalize = (value) => {
        const raw = String(value || "").toLowerCase().trim().replace(/[^a-z0-9]+/g, " ").trim();
        const compact = raw.replace(/\s+/g, "");
        return ALIASES[raw] || ALIASES[compact] || raw;
    };

    const splitSkills = (value) => String(value || "")
        .split(/[,;\n]+/)
        .map(item => item.trim())
        .filter(Boolean);

    const allRoles = () => ROLE_GROUPS.flatMap(group => group.roles);

    const populateRoleSelect = () => {
        const select = document.getElementById("targetRole");
        if (!select || select.dataset.populated === "true") return;
        ROLE_GROUPS.forEach(group => {
            const optgroup = document.createElement("optgroup");
            optgroup.label = group.label;
            group.roles.forEach(role => {
                const option = document.createElement("option");
                option.value = role.name;
                option.textContent = role.name;
                optgroup.appendChild(option);
            });
            select.appendChild(optgroup);
        });
        select.dataset.populated = "true";
    };

    const updateDegreeSuggestions = () => {
        const degree = document.getElementById("educationBackground");
        const target = document.getElementById("degreeCareerSuggestions");
        if (!degree || !target) return;
        const profile = DEGREE_PROFILES[degree.value];
        if (!profile) {
            target.textContent = "Choose a degree to see common career directions. You can still select any role from the full catalogue.";
            return;
        }
        target.textContent = "Common directions for " + profile.label + ": " +
            profile.suggestions.join(" • ") +
            ". These are suggestions only; every career role remains available.";
    };

    const buildReport = (roleName, degreeKey, currentSkills) => {
        const role = allRoles().find(item => item.name === roleName);
        const degree = DEGREE_PROFILES[degreeKey] || null;
        let title;
        let description;
        let basis;
        let requiredSkills;

        if (role) {
            title = role.name;
            description = role.description;
            basis = "Target-role analysis";
            requiredSkills = role.skills.slice();
        } else if (degree) {
            title = degree.label + " skills pathway";
            description = "A transferable-skills snapshot based on this education background. Choose a target role for a more specific comparison.";
            basis = "Degree-based analysis";
            requiredSkills = degree.skills.slice();
        } else {
            throw new Error("Choose a target career role or an education background before analyzing.");
        }

        const userList = Array.isArray(currentSkills) ? currentSkills : splitSkills(currentSkills);
        const userSet = new Set(userList.map(normalize));
        const matched = requiredSkills.filter(skill => userSet.has(normalize(skill)));
        const missing = requiredSkills.filter(skill => !userSet.has(normalize(skill)));
        const percentage = requiredSkills.length ? Math.round((matched.length / requiredSkills.length) * 100) : 0;

        const phases = [];
        if (missing.length) {
            const phaseGroups = [
                { title: "Build the foundations", skills: missing.slice(0, 2), timing: "Start here" },
                { title: "Develop practical capability", skills: missing.slice(2, 4), timing: "Next" },
                { title: "Apply and demonstrate", skills: missing.slice(4), timing: "Then" }
            ].filter(item => item.skills.length);
            phaseGroups.forEach(item => phases.push(item));
        } else {
            phases.push({ title: "Practice and demonstrate your strengths", skills: ["Build a small project", "Create a portfolio example", "Ask for feedback"], timing: "Next steps" });
        }

        const resources = [];
        const resourceSeen = new Set();
        missing.forEach(skill => {
            const key = normalize(skill).replace(/\s+/g, "");
            const resource = RESOURCES[key] || RESOURCES[normalize(skill)];
            if (resource && !resourceSeen.has(resource[1])) {
                resourceSeen.add(resource[1]);
                resources.push({ skill, label: resource[0], url: resource[1] });
            }
        });

        return {
            analysis_title: title,
            description,
            analysis_basis: basis,
            degree_key: degreeKey || "",
            degree_label: degree ? degree.label : "Not specified",
            target_role: role ? role.name : "",
            current_skills: userList,
            required_skills: requiredSkills,
            matched_skills: matched,
            missing_skills: missing,
            match_percentage: percentage,
            phases,
            resources,
            generated_at: new Date().toISOString(),
            note: "This is a skill-coverage guide based on the skills entered and a role/degree checklist. It is not a hiring prediction, qualification check or certification."
        };
    };

    const node = (tag, className, text) => {
        const item = document.createElement(tag);
        if (className) item.className = className;
        if (text !== undefined && text !== null) item.textContent = String(text);
        return item;
    };

    const renderSkillGapReport = (report, options = {}) => {
        const results = document.getElementById("skillGapResults");
        const content = document.getElementById("skillGapContent");
        if (!results || !content || !report) return;

        const current = report.current_skills || [];
        const matched = report.matched_skills || [];
        const missing = report.missing_skills || [];
        const required = report.required_skills || [...matched, ...missing];
        const score = Math.max(0, Math.min(100, Number(report.match_percentage) || 0));

        content.replaceChildren();
        const wrapper = node("div", "career-report");
        const header = node("div", "career-report-header");
        const headline = node("div", "career-report-heading");
        headline.append(
            node("span", "career-report-eyebrow", report.analysis_basis || "CAREERAI SKILL REPORT"),
            node("h2", "", report.analysis_title || report.target_role || "Career skills report"),
            node("p", "", report.description || "Review your current strengths and the skills to develop next.")
        );
        if (options.saved) headline.appendChild(node("span", "career-report-saved-tag", "Saved report"));
        const ring = node("div", "career-score-ring");
        ring.style.setProperty("--score", score + "%");
        ring.append(
            node("strong", "", score + "%"),
            node("span", "", "skill match")
        );
        header.append(headline, ring);
        wrapper.appendChild(header);

        const statGrid = node("div", "career-report-stats");
        [
            ["Matched skills", matched.length, "career-stat-positive"],
            ["Skills to develop", missing.length, "career-stat-focus"],
            ["Skills entered", current.length, ""],
            ["Education", report.degree_label || "Not specified", ""]
        ].forEach(([label, value, extra]) => {
            const stat = node("div", "career-stat-card " + extra);
            stat.append(node("span", "career-stat-label", label), node("strong", "career-stat-value", value));
            statGrid.appendChild(stat);
        });
        wrapper.appendChild(statGrid);

        const enteredCard = node("section", "career-report-section");
        enteredCard.append(node("h3", "", "Skills you entered"), node("p", "career-report-help", "Your original skill list is kept visible so you can compare it with the checklist."));
        const enteredChips = node("div", "career-skill-chips");
        (current.length ? current : ["No current skills entered"]).forEach(skill => enteredChips.appendChild(node("span", "career-skill-chip is-current", skill)));
        enteredCard.appendChild(enteredChips);
        wrapper.appendChild(enteredCard);

        const strengthsCard = node("section", "career-report-section");
        strengthsCard.append(node("h3", "", "Your current strengths"), node("p", "career-report-help", "These checklist areas matched the skills you entered."));
        const matchedChips = node("div", "career-skill-chips");
        (matched.length ? matched : ["No checklist skills matched yet"]).forEach(skill => matchedChips.appendChild(node("span", "career-skill-chip is-matched", skill)));
        strengthsCard.appendChild(matchedChips);
        wrapper.appendChild(strengthsCard);

        const gapsCard = node("section", "career-report-section");
        gapsCard.append(node("h3", "", "Skills to develop"), node("p", "career-report-help", "Prioritize the gaps that matter most to your chosen direction."));
        const gapChips = node("div", "career-skill-chips");
        (missing.length ? missing : ["No gaps in this checklist"]).forEach(skill => gapChips.appendChild(node("span", "career-skill-chip is-gap", skill)));
        gapsCard.appendChild(gapChips);
        wrapper.appendChild(gapsCard);

        const roadmap = node("section", "career-report-section");
        roadmap.append(node("h3", "", "Your learning roadmap"), node("p", "career-report-help", "A suggested sequence, not a fixed deadline."));
        const phases = Array.isArray(report.phases) ? report.phases : [];
        if (phases.length) {
            const phaseList = node("div", "career-roadmap");
            phases.forEach((phase, index) => {
                const card = node("article", "career-roadmap-step");
                const number = node("span", "career-roadmap-number", String(index + 1));
                const detail = node("div", "career-roadmap-detail");
                detail.append(node("span", "career-roadmap-timing", phase.timing || "Next step"), node("h4", "", phase.title || "Learning step"));
                const list = node("p", "", (phase.skills || []).join(" • "));
                detail.appendChild(list);
                card.append(number, detail);
                phaseList.appendChild(card);
            });
            roadmap.appendChild(phaseList);
        } else {
            roadmap.appendChild(node("p", "", "Choose a learning goal to build your next step."));
        }
        wrapper.appendChild(roadmap);

        const resourceList = Array.isArray(report.resources) ? report.resources : [];
        const resourceSection = node("section", "career-report-section");
        resourceSection.append(node("h3", "", "Recommended learning resources"), node("p", "career-report-help", "A few starting points for the gaps in this report."));
        if (resourceList.length) {
            const list = node("div", "career-resource-list");
            resourceList.forEach(resource => {
                const item = node("a", "career-resource-link");
                item.href = resource.url;
                item.target = "_blank";
                item.rel = "noopener noreferrer";
                item.append(node("span", "career-resource-skill", resource.skill), node("strong", "", resource.label), node("span", "career-resource-arrow", "↗"));
                list.appendChild(item);
            });
            resourceSection.appendChild(list);
        } else {
            resourceSection.appendChild(node("p", "", "No direct resource links are listed for these skills yet. Use the skill names above as a study checklist and choose reputable course material."));
        }
        wrapper.appendChild(resourceSection);

        const note = node("p", "career-report-note", report.note || "Skill-coverage guide only; not a hiring prediction or certification.");
        wrapper.appendChild(note);

        const actions = node("div", "career-report-actions");
        const printButton = node("button", "career-report-button primary", "Print / Save as PDF");
        printButton.type = "button";
        printButton.addEventListener("click", () => window.print());
        const historyButton = node("button", "career-report-button secondary", "Back to saved history");
        historyButton.type = "button";
        historyButton.addEventListener("click", () => {
            const history = document.getElementById("skillGapHistoryCard");
            if (history) history.scrollIntoView({ behavior: "smooth", block: "start" });
        });
        actions.append(printButton, historyButton);
        wrapper.appendChild(actions);

        content.appendChild(wrapper);
        results.style.display = "block";
        results.scrollIntoView({ behavior: "smooth", block: "start" });
    };

    const formatDate = value => {
        if (!value) return "Date not available";
        const date = new Date(value);
        return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
    };

    const loadSkillGapHistory = async () => {
        const box = document.getElementById("skillGapHistoryList");
        if (!box) return;
        box.replaceChildren(node("p", "career-history-status", "Loading your saved reports..."));
        try {
            const response = await fetch("/api/skill-gap", { headers: { "Accept": "application/json" } });
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.message || "Could not load saved history.");
            if (!Array.isArray(data.history) || !data.history.length) {
                box.replaceChildren(node("p", "career-history-status", "No saved skill gap reports yet. Complete an analysis and it will appear here."));
                return;
            }
            const list = node("div", "career-history-list");
            data.history.forEach(item => {
                const card = node("article", "career-history-card");
                const info = node("div", "career-history-info");
                info.append(
                    node("strong", "", (item.report_data && item.report_data.analysis_title) || item.target_role || "Career pathway"),
                    node("span", "", formatDate(item.created_at)),
                    node("small", "", (item.matched_skills || []).length + " matched • " + (item.missing_skills || []).length + " to develop")
                );
                const score = node("strong", "career-history-score", (Number(item.match_percentage) || 0) + "%");
                const button = node("button", "career-history-view", "View report");
                button.type = "button";
                button.addEventListener("click", () => loadSkillGapRecord(item.id));
                card.append(info, score, button);
                list.appendChild(card);
            });
            box.replaceChildren(list);
        } catch (error) {
            box.replaceChildren(node("p", "career-history-status is-error", error.message || "Could not load saved history."));
        }
    };

    const loadSkillGapRecord = async recordId => {
        const content = document.getElementById("skillGapContent");
        if (content) content.replaceChildren(node("p", "career-history-status", "Opening your saved report..."));
        try {
            const response = await fetch("/api/skill-gap/" + encodeURIComponent(recordId), { headers: { "Accept": "application/json" } });
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.message || "Could not open this report.");
            const record = data.record;
            const saved = record.report_data || {};
            let report;
            if (saved.required_skills && Array.isArray(saved.required_skills)) {
                report = {
                    ...saved,
                    current_skills: record.current_skills || saved.current_skills || [],
                    matched_skills: record.matched_skills || saved.matched_skills || [],
                    missing_skills: record.missing_skills || saved.missing_skills || [],
                    match_percentage: Number(record.match_percentage) || saved.match_percentage || 0
                };
            } else {
                const degreeOnly = /^Degree:\\s*([A-Za-z0-9_]+)/.exec(String(record.target_role || ""));
                const roleOnly = degreeOnly ? "" : record.target_role;
                report = buildReport(roleOnly, saved.degree_key || (degreeOnly ? degreeOnly[1] : ""), record.current_skills || []);
                report.matched_skills = record.matched_skills || report.matched_skills;
                report.missing_skills = record.missing_skills || report.missing_skills;
                report.match_percentage = Number(record.match_percentage) || report.match_percentage;
            }
            renderSkillGapReport(report, { saved: true });
        } catch (error) {
            if (content) content.replaceChildren(node("p", "career-history-status is-error", error.message || "Could not open this report."));
            const results = document.getElementById("skillGapResults");
            if (results) results.style.display = "block";
        }
    };

    const submitSkillGapForm = async event => {
        event.preventDefault();
        const role = document.getElementById("targetRole").value;
        const degree = document.getElementById("educationBackground").value;
        const input = document.getElementById("currentSkills").value;
        const skills = splitSkills(input);
        const status = document.getElementById("skillGapSaveStatus");

        if (!skills.length) {
            if (status) status.textContent = "Enter at least one current skill, separated by commas.";
            return;
        }
        let report;
        try {
            report = buildReport(role, degree, skills);
        } catch (error) {
            if (status) status.textContent = error.message;
            return;
        }

        renderSkillGapReport(report);
        if (status) status.textContent = "Saving this report to your history...";
        try {
            const response = await fetch("/api/skill-gap", {
                method: "POST",
                headers: { "Content-Type": "application/json", "Accept": "application/json" },
                body: JSON.stringify({
                    target_role: report.target_role || ("Degree: " + report.degree_key),
                    current_skills: report.current_skills,
                    matched_skills: report.matched_skills,
                    missing_skills: report.missing_skills,
                    match_percentage: report.match_percentage,
                    report_data: report
                })
            });
            const data = await response.json();
            if (!response.ok || !data.success) throw new Error(data.message || "The report could not be saved.");
            if (status) status.textContent = "Report saved. Open it again anytime from Saved Skill Gap History.";
            await loadSkillGapHistory();
        } catch (error) {
            if (status) status.textContent = "Report shown, but not saved: " + (error.message || "Please try again.");
        }
    };

    document.addEventListener("DOMContentLoaded", () => {
        populateRoleSelect();
        updateDegreeSuggestions();
        const degree = document.getElementById("educationBackground");
        if (degree) degree.addEventListener("change", updateDegreeSuggestions);
        const form = document.getElementById("skillGapForm");
        if (form) form.addEventListener("submit", submitSkillGapForm);
    });

    window.CareerPaths = {
        roleGroups: ROLE_GROUPS,
        degreeProfiles: DEGREE_PROFILES,
        populateRoleSelect,
        updateDegreeSuggestions,
        buildReport,
        renderSkillGapReport,
        loadSkillGapHistory,
        loadSkillGapRecord
    };
})();
