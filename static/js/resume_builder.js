/* ==========================================================================
   CAREERAI RESUME BUILDER - CLIENT CONTROLLER & LIVE A4 RENDERER
   ========================================================================== */
(function () {
    "use strict";

    const PHOTO_MAX_BYTES = 2 * 1024 * 1024;
    const CERT_MAX_BYTES = 5 * 1024 * 1024;

    const TECH_SKILL_GROUPS = [
        {
            key: "programming_languages",
            otherKey: "programming_other",
            label: "Programming Languages",
            options: ["C", "C++", "Python", "Java"],
            otherPlaceholder: "Other Languages (comma-separated, e.g., TypeScript, Go)"
        },
        {
            key: "web_technologies",
            otherKey: "web_other",
            label: "Web Technologies",
            options: ["HTML", "CSS", "JavaScript", "Flask"],
            otherPlaceholder: "Other Technologies (e.g., React, Django, REST APIs)"
        },
        {
            key: "database_technologies",
            otherKey: "database_other",
            label: "Database Technologies",
            options: ["MySQL", "SQLite", "PostgreSQL"],
            otherPlaceholder: "Other Databases (e.g., MongoDB, Redis)"
        },
        {
            key: "developer_tools",
            otherKey: "tools_other",
            label: "Developer Tools",
            options: ["Visual Studio Code", "Git", "GitHub", "Postman"],
            otherPlaceholder: "Other Tools (e.g., Docker, Linux, Figma)"
        },
        {
            key: "other_skills",
            otherKey: "other_custom",
            label: "Other Technical Skills",
            options: [
                "Data Structures and Algorithms",
                "Problem Solving",
                "Database Management",
                "Software Development"
            ],
            otherPlaceholder: "Additional technical skills (comma-separated)"
        }
    ];

    const SOFT_SKILL_OPTIONS = [
        "Communication",
        "Leadership",
        "Teamwork",
        "Problem-Solving",
        "Time Management",
        "Critical Thinking",
        "Adaptability",
        "Decision-Making",
        "Creativity",
        "Collaboration"
    ];

    const HOBBY_GROUPS = [
        {
            key: "technical",
            label: "Technical Interests",
            options: ["Coding Challenges", "Open Source Contribution", "Tech Blogging", "Building Side Projects", "IoT / Robotics", "UI/UX Exploration"]
        },
        {
            key: "creative",
            label: "Creative Interests",
            options: ["Photography", "Writing", "Sketching / Art", "Music", "Video Editing", "Graphic Design"]
        },
        {
            key: "personal",
            label: "Personal Interests",
            options: ["Reading", "Travelling", "Chess", "Badminton / Cricket", "Fitness", "Community Volunteering"]
        }
    ];

    const EDU_CATEGORIES = [
        "B.E. / B.Tech",
        "Bachelor's Degree",
        "Diploma",
        "PUC / 12th Standard",
        "SSLC / 10th Standard",
        "Other Qualifications"
    ];

    const LANGUAGE_PROFICIENCY = ["Basic", "Intermediate", "Fluent", "Native"];

    const EXTRACURRICULAR_CATEGORIES = [
        "College Events",
        "Technical Fests",
        "Volunteering",
        "Sports",
        "Student Clubs",
        "Workshops",
        "Cultural Activities",
        "Other Activities"
    ];

    const bootstrapEl = document.getElementById("rbBootstrapData");
    const bootstrap = bootstrapEl ? JSON.parse(bootstrapEl.textContent || "{}") : {};

    function emptyResumeData() {
        return {
            personal_info: {
                full_name: bootstrap.studentName || "",
                job_title: "",
                phone: "",
                email: bootstrap.studentEmail || "",
                city: "",
                state: "",
                country: "",
                linkedin_url: "",
                github_url: "",
                portfolio_url: ""
            },
            career_objective: "",
            professional_summary: "",
            education: [],
            technical_skills: {
                programming_languages: [],
                programming_other: "",
                web_technologies: [],
                web_other: "",
                database_technologies: [],
                database_other: "",
                developer_tools: [],
                tools_other: "",
                other_skills: [],
                other_custom: ""
            },
            projects: [],
            experience: [],
            certifications: [],
            achievements: [],
            soft_skills: {
                selected: [],
                custom: ""
            },
            hobbies: {
                technical: [],
                creative: [],
                personal: [],
                custom: []
            },
            languages: [],
            extracurricular: [],
            personal_details: {
                date_of_birth: "",
                gender: "",
                marital_status: "",
                nationality: "",
                current_location: "",
                additional_portfolio_url: ""
            },
            personal_detail_visibility: {
                date_of_birth: false,
                gender: false,
                marital_status: false,
                nationality: true,
                current_location: true,
                additional_portfolio_url: true
            },
            declaration: {
                text: "",
                place: "",
                date: "",
                signature_name: ""
            },
            section_visibility: {
                experience: true,
                personal_details: true,
                declaration: true
            }
        };
    }

    const appState = {
        resumes: Array.isArray(bootstrap.resumes) ? bootstrap.resumes : [],
        activeResumeId: null,
        title: "My Resume",
        template: "classic",
        isDraft: true,
        photoFileId: null,
        photoUrl: null,
        zoomMode: "fit",
        data: emptyResumeData()
    };

    // DOM References
    const el = {
        selector: document.getElementById("resumeSelector"),
        titleInput: document.getElementById("resumeTitleInput"),
        statusPill: document.getElementById("resumeStatusPill"),
        progressFill: document.getElementById("progressFill"),
        progressText: document.getElementById("progressText"),
        alert: document.getElementById("rbAlert"),
        alertMsg: document.getElementById("rbAlertMsg"),
        alertClose: document.getElementById("rbAlertClose"),
        workspace: document.getElementById("rbWorkspace"),
        photoThumbBox: document.getElementById("photoThumbBox"),
        photoInput: document.getElementById("profilePhotoInput"),
        uploadPhotoBtn: document.getElementById("uploadPhotoBtn"),
        removePhotoBtn: document.getElementById("removePhotoBtn"),
        a4Viewport: document.getElementById("a4Viewport"),
        a4ScaleFrame: document.getElementById("a4ScaleFrame"),
        a4Sheet: document.getElementById("a4Sheet"),
        previewNote: document.getElementById("previewTemplateNote"),
        certModalBackdrop: document.getElementById("certModalBackdrop"),
        certModalTitle: document.getElementById("certModalTitle"),
        certModalDownload: document.getElementById("certModalDownload"),
        certModalBody: document.getElementById("certModalBody"),
        certModalClose: document.getElementById("certModalClose")
    };

    // Helpers
    function escapeHtml(str) {
        if (str === null || str === undefined) return "";
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function showToast(message, type = "info") {
        el.alert.className = `rb-alert is-visible rb-alert-${type}`;
        el.alertMsg.textContent = message;
    }

    function hideToast() {
        el.alert.className = "rb-alert";
    }

    function formatBytes(bytes) {
        if (!bytes) return "";
        if (bytes < 1024) return `${bytes} B`;
        if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
        return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    }

    function mergeDataWithDefaults(raw) {
        const base = emptyResumeData();
        const src = raw && typeof raw === "object" ? raw : {};
        return {
            personal_info: Object.assign({}, base.personal_info, src.personal_info || {}),
            career_objective: src.career_objective || "",
            professional_summary: src.professional_summary || "",
            education: Array.isArray(src.education) ? src.education : [],
            technical_skills: Object.assign({}, base.technical_skills, src.technical_skills || {}),
            projects: Array.isArray(src.projects) ? src.projects : [],
            experience: Array.isArray(src.experience) ? src.experience : [],
            certifications: Array.isArray(src.certifications) ? src.certifications : [],
            achievements: Array.isArray(src.achievements) ? src.achievements : [],
            soft_skills: Object.assign({}, base.soft_skills, src.soft_skills || {}),
            hobbies: Object.assign({}, base.hobbies, src.hobbies || {}),
            languages: Array.isArray(src.languages) ? src.languages : [],
            extracurricular: Array.isArray(src.extracurricular) ? src.extracurricular : [],
            personal_details: Object.assign({}, base.personal_details, src.personal_details || {}),
            personal_detail_visibility: Object.assign({}, base.personal_detail_visibility, src.personal_detail_visibility || {}),
            declaration: Object.assign({}, base.declaration, src.declaration || {}),
            section_visibility: Object.assign({}, base.section_visibility, src.section_visibility || {})
        };
    }

    // ----------------- Load / Switch Resumes -----------------

    function renderResumeSelector() {
        el.selector.innerHTML = "";
        const placeholderOpt = document.createElement("option");
        placeholderOpt.value = "";
        placeholderOpt.textContent = appState.resumes.length
            ? "-- New / Unsaved Resume --"
            : "Unsaved Draft (New Resume)";
        el.selector.appendChild(placeholderOpt);

        appState.resumes.forEach(r => {
            const opt = document.createElement("option");
            opt.value = String(r.id);
            const tag = r.is_draft ? "[Draft]" : "[Saved]";
            opt.textContent = `${tag} ${r.title || "Untitled Resume"}`;
            el.selector.appendChild(opt);
        });

        el.selector.value = appState.activeResumeId ? String(appState.activeResumeId) : "";
        el.titleInput.value = appState.title || "My Resume";

        if (appState.isDraft) {
            el.statusPill.textContent = "Draft";
            el.statusPill.className = "rb-status-pill rb-status-draft";
        } else {
            el.statusPill.textContent = "Saved";
            el.statusPill.className = "rb-status-pill rb-status-saved";
        }
    }

    function loadResumeIntoEditor(resumeObj) {
        if (!resumeObj) {
            appState.activeResumeId = null;
            appState.title = "My Resume";
            appState.template = "classic";
            appState.isDraft = true;
            appState.photoFileId = null;
            appState.photoUrl = null;
            appState.data = emptyResumeData();
        } else {
            appState.activeResumeId = resumeObj.id;
            appState.title = resumeObj.title || "My Resume";
            appState.template = resumeObj.template || "classic";
            appState.isDraft = Boolean(resumeObj.is_draft);
            appState.photoFileId = resumeObj.photo_file_id || null;
            appState.photoUrl = resumeObj.photo_url || null;
            appState.data = mergeDataWithDefaults(resumeObj.data);
        }
        syncAllInputsFromState();
        renderResumeSelector();
        updateTemplateButtons();
        renderPreview();
    }

    // ----------------- Sync Form Controls -----------------

    function syncPhotoUI() {
        if (appState.photoUrl) {
            el.photoThumbBox.innerHTML = `<img src="${escapeHtml(appState.photoUrl)}" alt="Profile photo">`;
            el.removePhotoBtn.hidden = false;
        } else {
            el.photoThumbBox.innerHTML = `<span class="rb-photo-placeholder">No Photo</span>`;
            el.removePhotoBtn.hidden = true;
        }
    }

    function syncScalarFields() {
        const pi = appState.data.personal_info;
        document.getElementById("piFullName").value = pi.full_name || "";
        document.getElementById("piJobTitle").value = pi.job_title || "";
        document.getElementById("piPhone").value = pi.phone || "";
        document.getElementById("piEmail").value = pi.email || "";
        document.getElementById("piCity").value = pi.city || "";
        document.getElementById("piState").value = pi.state || "";
        document.getElementById("piCountry").value = pi.country || "";
        document.getElementById("piLinkedin").value = pi.linkedin_url || "";
        document.getElementById("piGithub").value = pi.github_url || "";
        document.getElementById("piPortfolio").value = pi.portfolio_url || "";

        document.getElementById("careerObjective").value = appState.data.career_objective || "";
        document.getElementById("professionalSummary").value = appState.data.professional_summary || "";

        const pd = appState.data.personal_details;
        document.getElementById("pdDateOfBirth").value = pd.date_of_birth || "";
        document.getElementById("pdGender").value = pd.gender || "";
        document.getElementById("pdMaritalStatus").value = pd.marital_status || "";
        document.getElementById("pdNationality").value = pd.nationality || "";
        document.getElementById("pdCurrentLocation").value = pd.current_location || "";
        document.getElementById("pdAdditionalPortfolio").value = pd.additional_portfolio_url || "";

        const pdVis = appState.data.personal_detail_visibility;
        document.getElementById("pdShowDateOfBirth").checked = pdVis.date_of_birth === true;
        document.getElementById("pdShowGender").checked = pdVis.gender === true;
        document.getElementById("pdShowMaritalStatus").checked = pdVis.marital_status === true;
        document.getElementById("pdShowNationality").checked = pdVis.nationality !== false;
        document.getElementById("pdShowCurrentLocation").checked = pdVis.current_location !== false;
        document.getElementById("pdShowAdditionalPortfolio").checked = pdVis.additional_portfolio_url !== false;

        const decl = appState.data.declaration;
        document.getElementById("declText").value = decl.text || "";
        document.getElementById("declPlace").value = decl.place || "";
        document.getElementById("declDate").value = decl.date || "";
        document.getElementById("declSignature").value = decl.signature_name || "";

        const vis = appState.data.section_visibility;
        document.getElementById("toggleExperience").checked = vis.experience !== false;
        document.getElementById("togglePersonalDetails").checked = vis.personal_details !== false;
        document.getElementById("toggleDeclaration").checked = vis.declaration !== false;
    }

    function renderTechSkillsUI() {
        const container = document.getElementById("techSkillsContainer");
        container.innerHTML = "";
        const ts = appState.data.technical_skills;

        TECH_SKILL_GROUPS.forEach(group => {
            const box = document.createElement("div");
            box.className = "rb-chip-group";

            const title = document.createElement("p");
            title.className = "rb-chip-group-title";
            title.textContent = group.label;
            box.appendChild(title);

            const list = document.createElement("div");
            list.className = "rb-chip-list";
            const selectedArr = Array.isArray(ts[group.key]) ? ts[group.key] : [];

            group.options.forEach(opt => {
                const chip = document.createElement("button");
                chip.type = "button";
                chip.className = "rb-chip" + (selectedArr.includes(opt) ? " selected" : "");
                chip.textContent = (selectedArr.includes(opt) ? "✓ " : "+ ") + opt;
                chip.addEventListener("click", () => {
                    const arr = Array.isArray(ts[group.key]) ? ts[group.key] : [];
                    const idx = arr.indexOf(opt);
                    if (idx >= 0) arr.splice(idx, 1);
                    else arr.push(opt);
                    ts[group.key] = arr;
                    renderTechSkillsUI();
                    renderPreview();
                });
                list.appendChild(chip);
            });
            box.appendChild(list);

            const field = document.createElement("div");
            field.className = "rb-field";
            const inp = document.createElement("input");
            inp.type = "text";
            inp.placeholder = group.otherPlaceholder;
            inp.value = ts[group.otherKey] || "";
            inp.addEventListener("input", e => {
                ts[group.otherKey] = e.target.value;
                renderPreview();
            });
            field.appendChild(inp);
            box.appendChild(field);

            container.appendChild(box);
        });
    }

    function renderSoftSkillsUI() {
        const container = document.getElementById("softSkillsContainer");
        container.innerHTML = "";
        const ss = appState.data.soft_skills;
        const selectedArr = Array.isArray(ss.selected) ? ss.selected : [];

        const list = document.createElement("div");
        list.className = "rb-chip-list";
        SOFT_SKILL_OPTIONS.forEach(opt => {
            const chip = document.createElement("button");
            chip.type = "button";
            chip.className = "rb-chip" + (selectedArr.includes(opt) ? " selected" : "");
            chip.textContent = (selectedArr.includes(opt) ? "✓ " : "+ ") + opt;
            chip.addEventListener("click", () => {
                const arr = Array.isArray(ss.selected) ? ss.selected : [];
                const idx = arr.indexOf(opt);
                if (idx >= 0) arr.splice(idx, 1);
                else arr.push(opt);
                ss.selected = arr;
                renderSoftSkillsUI();
                renderPreview();
            });
            list.appendChild(chip);
        });
        container.appendChild(list);

        const field = document.createElement("div");
        field.className = "rb-field";
        const label = document.createElement("label");
        label.textContent = "Custom Soft Skills (comma-separated)";
        const inp = document.createElement("input");
        inp.type = "text";
        inp.placeholder = "e.g., Public Speaking, Conflict Resolution";
        inp.value = ss.custom || "";
        inp.addEventListener("input", e => {
            ss.custom = e.target.value;
            renderPreview();
        });
        field.append(label, inp);
        container.appendChild(field);
    }

    function renderHobbiesUI() {
        const container = document.getElementById("hobbiesContainer");
        container.innerHTML = "";
        const hb = appState.data.hobbies;

        HOBBY_GROUPS.forEach(group => {
            const box = document.createElement("div");
            box.className = "rb-chip-group";
            const title = document.createElement("p");
            title.className = "rb-chip-group-title";
            title.textContent = group.label;
            box.appendChild(title);

            const list = document.createElement("div");
            list.className = "rb-chip-list";
            const arr = Array.isArray(hb[group.key]) ? hb[group.key] : [];
            group.options.forEach(opt => {
                const chip = document.createElement("button");
                chip.type = "button";
                chip.className = "rb-chip" + (arr.includes(opt) ? " selected" : "");
                chip.textContent = (arr.includes(opt) ? "✓ " : "+ ") + opt;
                chip.addEventListener("click", () => {
                    const target = Array.isArray(hb[group.key]) ? hb[group.key] : [];
                    const idx = target.indexOf(opt);
                    if (idx >= 0) target.splice(idx, 1);
                    else target.push(opt);
                    hb[group.key] = target;
                    renderHobbiesUI();
                    renderPreview();
                });
                list.appendChild(chip);
            });
            box.appendChild(list);
            container.appendChild(box);
        });

        const field = document.createElement("div");
        field.className = "rb-field";
        const label = document.createElement("label");
        label.textContent = "Custom Hobbies / Interests (comma-separated)";
        const inp = document.createElement("input");
        inp.type = "text";
        inp.placeholder = "e.g., Robotics Club, Classical Guitar";
        inp.value = Array.isArray(hb.custom) ? hb.custom.join(", ") : (hb.custom || "");
        inp.addEventListener("input", e => {
            hb.custom = e.target.value.split(",").map(s => s.trim()).filter(Boolean);
            renderPreview();
        });
        field.append(label, inp);
        container.appendChild(field);
    }

    function makeEntryHeader(titleText, isCollapsed, onToggle, onRemove) {
        const hdr = document.createElement("div");
        hdr.className = "rb-entry-header";
        const h = document.createElement("h3");
        h.className = "rb-entry-title";
        h.textContent = titleText;
        const btns = document.createElement("div");
        btns.className = "rb-btn-row";

        const editBtn = document.createElement("button");
        editBtn.type = "button";
        editBtn.className = "rb-btn rb-btn-outline rb-btn-sm";
        editBtn.textContent = isCollapsed ? "✎ Edit" : "Done";
        editBtn.addEventListener("click", onToggle);

        const rmBtn = document.createElement("button");
        rmBtn.type = "button";
        rmBtn.className = "rb-btn rb-btn-danger rb-btn-sm";
        rmBtn.textContent = "Remove";
        rmBtn.addEventListener("click", onRemove);

        btns.append(editBtn, rmBtn);
        hdr.append(h, btns);
        return hdr;
    }

    function renderEducationList() {
        const list = document.getElementById("educationList");
        list.innerHTML = "";
        appState.data.education.forEach((edu, idx) => {
            const card = document.createElement("div");
            card.className = "rb-entry-item";
            const summaryTitle = edu.qualification || edu.category || `Education #${idx + 1}`;
            card.appendChild(
                makeEntryHeader(
                    `${summaryTitle}${edu.institution ? " — " + edu.institution : ""}`,
                    Boolean(edu._collapsed),
                    () => { edu._collapsed = !edu._collapsed; renderEducationList(); },
                    () => { appState.data.education.splice(idx, 1); renderEducationList(); renderPreview(); }
                )
            );
            if (!edu._collapsed) {
                const body = document.createElement("div");
                body.innerHTML = `
                    <div class="rb-grid-2">
                        <div class="rb-field">
                            <label>Category</label>
                            <select data-k="category">
                                ${EDU_CATEGORIES.map(c => `<option value="${escapeHtml(c)}" ${edu.category === c ? "selected" : ""}>${escapeHtml(c)}</option>`).join("")}
                            </select>
                        </div>
                        <div class="rb-field">
                            <label>Qualification / Degree</label>
                            <input type="text" data-k="qualification" value="${escapeHtml(edu.qualification || "")}" placeholder="e.g., B.E. in Computer Science">
                        </div>
                        <div class="rb-field">
                            <label>Institution Name</label>
                            <input type="text" data-k="institution" value="${escapeHtml(edu.institution || "")}" placeholder="e.g., National Institute of Technology">
                        </div>
                        <div class="rb-field">
                            <label>University / Board</label>
                            <input type="text" data-k="board_university" value="${escapeHtml(edu.board_university || "")}" placeholder="e.g., VTU / CBSE / State Board">
                        </div>
                        <div class="rb-field">
                            <label>Specialization / Branch</label>
                            <input type="text" data-k="specialization" value="${escapeHtml(edu.specialization || "")}" placeholder="e.g., Computer Science & Engineering">
                        </div>
                        <div class="rb-field">
                            <label>CGPA / Percentage</label>
                            <input type="text" data-k="score" value="${escapeHtml(edu.score || "")}" placeholder="e.g., 8.9 CGPA / 91.5%">
                        </div>
                    </div>
                    <div class="rb-grid-3">
                        <div class="rb-field">
                            <label>Year of Study</label>
                            <input type="text" data-k="year_of_study" value="${escapeHtml(edu.year_of_study || "")}" placeholder="e.g., 2023 - 2027">
                        </div>
                        <div class="rb-field">
                            <label>Year of Passing</label>
                            <input type="text" data-k="year_of_passing" value="${escapeHtml(edu.year_of_passing || "")}" placeholder="e.g., 2024">
                        </div>
                        <div class="rb-field">
                            <label>Expected Graduation Year</label>
                            <input type="text" data-k="expected_graduation_year" value="${escapeHtml(edu.expected_graduation_year || "")}" placeholder="e.g., 2027">
                        </div>
                    </div>
                `;
                body.querySelectorAll("input, select").forEach(ctrl => {
                    ctrl.addEventListener("input", e => {
                        edu[e.target.dataset.k] = e.target.value;
                        renderPreview();
                    });
                });
                card.appendChild(body);
            }
            list.appendChild(card);
        });
    }

    function renderProjectsList() {
        const list = document.getElementById("projectsList");
        list.innerHTML = "";
        appState.data.projects.forEach((proj, idx) => {
            const card = document.createElement("div");
            card.className = "rb-entry-item";
            card.appendChild(
                makeEntryHeader(
                    proj.name || `Project #${idx + 1}`,
                    Boolean(proj._collapsed),
                    () => { proj._collapsed = !proj._collapsed; renderProjectsList(); },
                    () => { appState.data.projects.splice(idx, 1); renderProjectsList(); renderPreview(); }
                )
            );
            if (!proj._collapsed) {
                const body = document.createElement("div");
                body.innerHTML = `
                    <div class="rb-grid-2">
                        <div class="rb-field">
                            <label>Project Name</label>
                            <input type="text" data-k="name" value="${escapeHtml(proj.name || "")}" placeholder="e.g., Smart Campus Assistant">
                        </div>
                        <div class="rb-field">
                            <label>Your Role</label>
                            <input type="text" data-k="role" value="${escapeHtml(proj.role || "")}" placeholder="e.g., Full-Stack Developer">
                        </div>
                    </div>
                    <div class="rb-field">
                        <label>Technologies Used</label>
                        <input type="text" data-k="technologies" value="${escapeHtml(proj.technologies || "")}" placeholder="e.g., Python, Flask, SQLite, JavaScript">
                    </div>
                    <div class="rb-field">
                        <label>Project Description</label>
                        <textarea data-k="description" placeholder="Briefly explain the problem solved and your implementation...">${escapeHtml(proj.description || "")}</textarea>
                    </div>
                    <div class="rb-field">
                        <label>Key Features (one per line)</label>
                        <textarea data-k="key_features" placeholder="• User authentication&#10;• Real-time search & analytics">${escapeHtml(proj.key_features || "")}</textarea>
                    </div>
                    <div class="rb-field">
                        <label>Project Outcome</label>
                        <input type="text" data-k="outcome" value="${escapeHtml(proj.outcome || "")}" placeholder="e.g., Reduced manual effort by 40% across 200+ users">
                    </div>
                    <div class="rb-grid-2">
                        <div class="rb-field">
                            <label>GitHub URL</label>
                            <input type="url" data-k="github_url" value="${escapeHtml(proj.github_url || "")}" placeholder="https://github.com/user/repo">
                        </div>
                        <div class="rb-field">
                            <label>Live Demo URL</label>
                            <input type="url" data-k="live_demo_url" value="${escapeHtml(proj.live_demo_url || "")}" placeholder="https://project-demo.onrender.com">
                        </div>
                    </div>
                `;
                body.querySelectorAll("input, textarea").forEach(ctrl => {
                    ctrl.addEventListener("input", e => {
                        proj[e.target.dataset.k] = e.target.value;
                        renderPreview();
                    });
                });
                card.appendChild(body);
            }
            list.appendChild(card);
        });
    }

    function renderExperienceList() {
        const list = document.getElementById("experienceList");
        list.innerHTML = "";
        appState.data.experience.forEach((exp, idx) => {
            const card = document.createElement("div");
            card.className = "rb-entry-item";
            card.appendChild(
                makeEntryHeader(
                    `${exp.position || "Position"}${exp.organization ? " — " + exp.organization : ""}`,
                    Boolean(exp._collapsed),
                    () => { exp._collapsed = !exp._collapsed; renderExperienceList(); },
                    () => { appState.data.experience.splice(idx, 1); renderExperienceList(); renderPreview(); }
                )
            );
            if (!exp._collapsed) {
                const body = document.createElement("div");
                body.innerHTML = `
                    <div class="rb-grid-3">
                        <div class="rb-field">
                            <label>Organization Name</label>
                            <input type="text" data-k="organization" value="${escapeHtml(exp.organization || "")}" placeholder="e.g., TechCorp India">
                        </div>
                        <div class="rb-field">
                            <label>Position</label>
                            <input type="text" data-k="position" value="${escapeHtml(exp.position || "")}" placeholder="e.g., Web Development Intern">
                        </div>
                        <div class="rb-field">
                            <label>Employment Type</label>
                            <input type="text" data-k="employment_type" value="${escapeHtml(exp.employment_type || "")}" placeholder="e.g., Internship / Part-time">
                        </div>
                    </div>
                    <div class="rb-grid-2">
                        <div class="rb-field">
                            <label>Start Date</label>
                            <input type="text" data-k="start_date" value="${escapeHtml(exp.start_date || "")}" placeholder="e.g., May 2026">
                        </div>
                        <div class="rb-field">
                            <label>End Date</label>
                            <input type="text" data-k="end_date" value="${escapeHtml(exp.end_date || "")}" placeholder="e.g., Jul 2026 or Present">
                        </div>
                    </div>
                    <div class="rb-field">
                        <label>Description</label>
                        <textarea data-k="description" placeholder="Overview of your work and team...">${escapeHtml(exp.description || "")}</textarea>
                    </div>
                    <div class="rb-field">
                        <label>Responsibilities (one per line)</label>
                        <textarea data-k="responsibilities" placeholder="• Built REST endpoints in Flask&#10;• Optimized SQL queries">${escapeHtml(exp.responsibilities || "")}</textarea>
                    </div>
                `;
                body.querySelectorAll("input, textarea").forEach(ctrl => {
                    ctrl.addEventListener("input", e => {
                        exp[e.target.dataset.k] = e.target.value;
                        renderPreview();
                    });
                });
                card.appendChild(body);
            }
            list.appendChild(card);
        });
    }

    function openCertPreviewModal(cert) {
        if (!cert.preview_url && !cert.file_id) return;
        const previewUrl = cert.preview_url || `/api/resume/files/${cert.file_id}`;
        const downloadUrl = cert.download_url || `/api/resume/files/${cert.file_id}?download=1`;
        el.certModalTitle.textContent = cert.file_name || cert.name || "Certificate Preview";
        el.certModalDownload.href = downloadUrl;
        el.certModalBody.innerHTML = "";
        if ((cert.file_mime || "").includes("pdf") || (cert.file_name || "").toLowerCase().endsWith(".pdf")) {
            const frame = document.createElement("iframe");
            frame.src = previewUrl;
            frame.title = "Certificate PDF Preview";
            el.certModalBody.appendChild(frame);
        } else {
            const img = document.createElement("img");
            img.src = previewUrl;
            img.alt = cert.file_name || "Certificate Image";
            el.certModalBody.appendChild(img);
        }
        el.certModalBackdrop.classList.add("open");
    }

    async function handleCertFileUpload(cert, file) {
        if (!file) return;
        const lower = file.name.toLowerCase();
        if (![".pdf", ".jpg", ".jpeg", ".png"].some(ext => lower.endsWith(ext))) {
            showToast("Certificate file must be PDF, JPG, JPEG, or PNG.", "error");
            return;
        }
        if (file.size > CERT_MAX_BYTES) {
            showToast("Certificate file exceeds the 5 MB limit.", "error");
            return;
        }
        const fd = new FormData();
        fd.append("certificate", file);
        if (appState.activeResumeId) fd.append("resume_id", String(appState.activeResumeId));
        if (cert.file_id) fd.append("replace_file_id", String(cert.file_id));

        showToast("Uploading certificate securely...", "info");
        try {
            const res = await fetch("/api/resume/certificates", { method: "POST", body: fd });
            const json = await res.json();
            if (!res.ok || !json.success) {
                showToast(json.message || "Certificate upload failed.", "error");
                return;
            }
            const f = json.file;
            cert.file_id = f.id;
            cert.file_name = f.original_name;
            cert.file_mime = f.mime_type;
            cert.file_size = f.file_size;
            cert.preview_url = f.preview_url;
            cert.download_url = f.download_url;
            if (!String(cert.name || "").trim()) {
                cert.name = String(f.original_name || "Certificate").replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").trim();
            }
            renderCertificationsList();
            renderPreview();
            showToast(`Certificate "${f.original_name}" uploaded! Click Save Draft or Save Resume to persist resume changes.`, "success");
        } catch (err) {
            showToast("Network error while uploading certificate. Existing data preserved.", "error");
        }
    }

    async function handleCertFileRemove(cert) {
        if (!cert.file_id) return;
        try {
            const res = await fetch(`/api/resume/files/${cert.file_id}`, { method: "DELETE" });
            const json = await res.json();
            if (!res.ok || !json.success) {
                showToast(json.message || "Could not remove certificate file.", "error");
                return;
            }
            cert.file_id = null;
            cert.file_name = null;
            cert.file_mime = null;
            cert.file_size = null;
            cert.preview_url = null;
            cert.download_url = null;
            renderCertificationsList();
            renderPreview();
            showToast("Certificate file removed.", "info");
        } catch (err) {
            showToast("Failed to remove certificate file.", "error");
        }
    }

    function renderCertificationsList() {
        const list = document.getElementById("certificationsList");
        list.innerHTML = "";
        appState.data.certifications.forEach((cert, idx) => {
            const card = document.createElement("div");
            card.className = "rb-entry-item";
            card.appendChild(
                makeEntryHeader(
                    cert.name || `Certificate #${idx + 1}`,
                    Boolean(cert._collapsed),
                    () => { cert._collapsed = !cert._collapsed; renderCertificationsList(); },
                    async () => {
                        if (cert.file_id) {
                            await fetch(`/api/resume/files/${cert.file_id}`, { method: "DELETE" }).catch(() => {});
                        }
                        appState.data.certifications.splice(idx, 1);
                        renderCertificationsList();
                        renderPreview();
                    }
                )
            );
            if (!cert._collapsed) {
                const body = document.createElement("div");
                body.innerHTML = `
                    <div class="rb-grid-2">
                        <div class="rb-field">
                            <label>Certificate Name</label>
                            <input type="text" data-k="name" value="${escapeHtml(cert.name || "")}" placeholder="e.g., Python for Everybody">
                        </div>
                        <div class="rb-field">
                            <label>Issuing Organization</label>
                            <input type="text" data-k="organization" value="${escapeHtml(cert.organization || "")}" placeholder="e.g., Coursera / AWS / NPTEL">
                        </div>
                        <div class="rb-field">
                            <label>Completion Date</label>
                            <input type="text" data-k="completion_date" value="${escapeHtml(cert.completion_date || "")}" placeholder="e.g., Aug 2026">
                        </div>
                        <div class="rb-field">
                            <label>Certificate ID</label>
                            <input type="text" data-k="certificate_id" value="${escapeHtml(cert.certificate_id || "")}" placeholder="e.g., CERT-987654">
                        </div>
                    </div>
                    <div class="rb-field">
                        <label>Verification URL</label>
                        <input type="url" data-k="verification_url" value="${escapeHtml(cert.verification_url || "")}" placeholder="https://verify.example.com/cert">
                    </div>
                    <div class="rb-cert-upload-row">
                        <div class="rb-cert-file-info">
                            ${cert.file_id
                                ? `📎 Uploaded: ${escapeHtml(cert.file_name || "Certificate")} (${formatBytes(cert.file_size)})`
                                : "No certificate document uploaded yet (PDF, JPG, JPEG, PNG • Max 5 MB)"}
                        </div>
                        <div class="rb-btn-row">
                            <input type="file" class="cert-file-input" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" hidden>
                            <button type="button" class="rb-btn rb-btn-secondary rb-btn-sm cert-upload-btn">
                                ${cert.file_id ? "↻ Replace File" : "⬆ Upload Certificate"}
                            </button>
                            ${cert.file_id ? `
                                <button type="button" class="rb-btn rb-btn-outline rb-btn-sm cert-preview-btn">👁 Preview</button>
                                <a class="rb-btn rb-btn-outline rb-btn-sm" href="${escapeHtml(cert.download_url || `/api/resume/files/${cert.file_id}?download=1`)}" download>⬇ Download</a>
                                <button type="button" class="rb-btn rb-btn-danger rb-btn-sm cert-remove-btn">Remove File</button>
                            ` : ""}
                        </div>
                    </div>
                `;
                body.querySelectorAll("input[data-k]").forEach(ctrl => {
                    ctrl.addEventListener("input", e => {
                        cert[e.target.dataset.k] = e.target.value;
                        renderPreview();
                    });
                });
                const fileInp = body.querySelector(".cert-file-input");
                body.querySelector(".cert-upload-btn").addEventListener("click", () => fileInp.click());
                fileInp.addEventListener("change", e => {
                    if (e.target.files[0]) handleCertFileUpload(cert, e.target.files[0]);
                });
                const prevBtn = body.querySelector(".cert-preview-btn");
                if (prevBtn) prevBtn.addEventListener("click", () => openCertPreviewModal(cert));
                const rmFileBtn = body.querySelector(".cert-remove-btn");
                if (rmFileBtn) rmFileBtn.addEventListener("click", () => handleCertFileRemove(cert));

                card.appendChild(body);
            }
            list.appendChild(card);
        });
    }

    function renderAchievementsList() {
        const list = document.getElementById("achievementsList");
        list.innerHTML = "";
        appState.data.achievements.forEach((ach, idx) => {
            if (typeof ach === "string") {
                ach = { title: ach, category: "Achievement", year: "", description: "" };
                appState.data.achievements[idx] = ach;
            }
            const card = document.createElement("div");
            card.className = "rb-entry-item";
            card.appendChild(
                makeEntryHeader(
                    ach.title || `Achievement #${idx + 1}`,
                    Boolean(ach._collapsed),
                    () => { ach._collapsed = !ach._collapsed; renderAchievementsList(); },
                    () => { appState.data.achievements.splice(idx, 1); renderAchievementsList(); renderPreview(); }
                )
            );
            if (!ach._collapsed) {
                const body = document.createElement("div");
                body.innerHTML = `
                    <div class="rb-grid-3">
                        <div class="rb-field">
                            <label>Achievement / Award Title</label>
                            <input type="text" data-k="title" value="${escapeHtml(ach.title || "")}" placeholder="e.g., Smart India Hackathon Finalist">
                        </div>
                        <div class="rb-field">
                            <label>Category</label>
                            <input type="text" data-k="category" value="${escapeHtml(ach.category || "")}" placeholder="Hackathon / Award / Academic">
                        </div>
                        <div class="rb-field">
                            <label>Year</label>
                            <input type="text" data-k="year" value="${escapeHtml(ach.year || "")}" placeholder="e.g., 2026">
                        </div>
                    </div>
                    <div class="rb-field">
                        <label>Details</label>
                        <input type="text" data-k="description" value="${escapeHtml(ach.description || "")}" placeholder="Short context or rank achieved">
                    </div>
                `;
                body.querySelectorAll("input").forEach(ctrl => {
                    ctrl.addEventListener("input", e => {
                        ach[e.target.dataset.k] = e.target.value;
                        renderPreview();
                    });
                });
                card.appendChild(body);
            }
            list.appendChild(card);
        });
    }

    function renderLanguagesList() {
        const list = document.getElementById("languagesList");
        list.innerHTML = "";
        appState.data.languages.forEach((lang, idx) => {
            const card = document.createElement("div");
            card.className = "rb-entry-item";
            card.innerHTML = `
                <div class="rb-grid-3" style="align-items: end;">
                    <div class="rb-field" style="margin-bottom:0;">
                        <label>Language</label>
                        <input type="text" data-k="language" value="${escapeHtml(lang.language || "")}" placeholder="e.g., English, Kannada, Hindi">
                    </div>
                    <div class="rb-field" style="margin-bottom:0;">
                        <label>Proficiency Level</label>
                        <select data-k="proficiency">
                            ${LANGUAGE_PROFICIENCY.map(p => `<option value="${p}" ${lang.proficiency === p ? "selected" : ""}>${p}</option>`).join("")}
                        </select>
                    </div>
                    <div class="rb-btn-row">
                        <button type="button" class="rb-btn rb-btn-danger rb-btn-sm lang-rm-btn">Remove</button>
                    </div>
                </div>
            `;
            card.querySelectorAll("input, select").forEach(ctrl => {
                ctrl.addEventListener("input", e => {
                    lang[e.target.dataset.k] = e.target.value;
                    renderPreview();
                });
            });
            card.querySelector(".lang-rm-btn").addEventListener("click", () => {
                appState.data.languages.splice(idx, 1);
                renderLanguagesList();
                renderPreview();
            });
            list.appendChild(card);
        });
    }

    function renderExtracurricularList() {
        const list = document.getElementById("extracurricularList");
        list.innerHTML = "";
        appState.data.extracurricular.forEach((ex, idx) => {
            const card = document.createElement("div");
            card.className = "rb-entry-item";
            card.appendChild(
                makeEntryHeader(
                    ex.title || ex.category || `Activity #${idx + 1}`,
                    Boolean(ex._collapsed),
                    () => { ex._collapsed = !ex._collapsed; renderExtracurricularList(); },
                    () => { appState.data.extracurricular.splice(idx, 1); renderExtracurricularList(); renderPreview(); }
                )
            );
            if (!ex._collapsed) {
                const body = document.createElement("div");
                body.innerHTML = `
                    <div class="rb-grid-2">
                        <div class="rb-field">
                            <label>Category</label>
                            <select data-k="category">
                                ${EXTRACURRICULAR_CATEGORIES.map(c => `<option value="${escapeHtml(c)}" ${ex.category === c ? "selected" : ""}>${escapeHtml(c)}</option>`).join("")}
                            </select>
                        </div>
                        <div class="rb-field">
                            <label>Activity / Event Title</label>
                            <input type="text" data-k="title" value="${escapeHtml(ex.title || "")}" placeholder="e.g., College Tech Fest Coordinator">
                        </div>
                        <div class="rb-field">
                            <label>Club / Organization / Role</label>
                            <input type="text" data-k="organization" value="${escapeHtml(ex.organization || "")}" placeholder="e.g., IEEE Student Branch">
                        </div>
                        <div class="rb-field">
                            <label>Year</label>
                            <input type="text" data-k="year" value="${escapeHtml(ex.year || "")}" placeholder="e.g., 2025 - 2026">
                        </div>
                    </div>
                    <div class="rb-field">
                        <label>Description</label>
                        <input type="text" data-k="description" value="${escapeHtml(ex.description || "")}" placeholder="Briefly describe your participation or contribution">
                    </div>
                `;
                body.querySelectorAll("input, select").forEach(ctrl => {
                    ctrl.addEventListener("input", e => {
                        ex[e.target.dataset.k] = e.target.value;
                        renderPreview();
                    });
                });
                card.appendChild(body);
            }
            list.appendChild(card);
        });
    }

    function syncAllInputsFromState() {
        syncPhotoUI();
        syncScalarFields();
        renderEducationList();
        renderTechSkillsUI();
        renderProjectsList();
        renderExperienceList();
        renderCertificationsList();
        renderAchievementsList();
        renderSoftSkillsUI();
        renderHobbiesUI();
        renderLanguagesList();
        renderExtracurricularList();
    }

    // ----------------- Completion Progress -----------------

    function updateProgress() {
        const d = appState.data;
        const checks = [
            Boolean(d.personal_info.full_name && d.personal_info.email),
            Boolean(d.career_objective.trim() || d.professional_summary.trim()),
            d.education.some(e => e.institution || e.qualification),
            TECH_SKILL_GROUPS.some(g => (d.technical_skills[g.key] || []).length > 0 || (d.technical_skills[g.otherKey] || "").trim()),
            d.projects.some(p => p.name || p.description),
            (d.certifications.length > 0 || d.achievements.length > 0),
            ((d.soft_skills.selected || []).length > 0 || (d.soft_skills.custom || "").trim()),
            d.languages.some(l => l.language && l.language.trim())
        ];
        const done = checks.filter(Boolean).length;
        const pct = Math.round((done / checks.length) * 100);
        el.progressFill.style.width = `${pct}%`;
        el.progressText.textContent = `${pct}% Complete`;
    }

    // ----------------- Live Pure-White A4 Preview -----------------

    function collectTechGroups() {
        const ts = appState.data.technical_skills;
        const out = [];
        TECH_SKILL_GROUPS.forEach(g => {
            const arr = Array.isArray(ts[g.key]) ? [...ts[g.key]] : [];
            const extra = (ts[g.otherKey] || "").split(",").map(s => s.trim()).filter(Boolean);
            const merged = [];
            const seen = new Set();
            [...arr, ...extra].forEach(item => {
                const low = item.toLowerCase();
                if (!seen.has(low)) {
                    seen.add(low);
                    merged.push(item);
                }
            });
            if (merged.length) out.push({ label: g.label, items: merged });
        });
        return out;
    }

    function collectSoftSkills() {
        const ss = appState.data.soft_skills;
        const arr = Array.isArray(ss.selected) ? [...ss.selected] : [];
        const extra = (ss.custom || "").split(",").map(s => s.trim()).filter(Boolean);
        return [...new Set([...arr, ...extra])];
    }

    function collectHobbies() {
        const hb = appState.data.hobbies;
        const out = [];
        HOBBY_GROUPS.forEach(g => {
            if (Array.isArray(hb[g.key]) && hb[g.key].length) {
                out.push({ label: g.label, items: hb[g.key] });
            }
        });
        if (Array.isArray(hb.custom) && hb.custom.length) {
            out.push({ label: "Other Interests", items: hb.custom });
        }
        return out;
    }

    function bulletsHtml(raw) {
        const lines = String(raw || "").split("\n").map(l => l.replace(/^[•\-*]\s*/, "").trim()).filter(Boolean);
        if (!lines.length) return "";
        return `<ul class="rv-bullets">${lines.map(l => `<li>${escapeHtml(l)}</li>`).join("")}</ul>`;
    }

    function formatDateForResume(value) {
        const match = String(value || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
        return match ? `${match[3]}/${match[2]}/${match[1]}` : String(value || "");
    }

    function certificateDisplayName(cert, index) {
        const typedName = String(cert.name || "").trim();
        if (typedName) return typedName;
        const uploadedName = String(cert.file_name || "").trim();
        if (uploadedName) {
            const withoutExtension = uploadedName.replace(/\.[^.]+$/, "");
            return withoutExtension.replace(/[_-]+/g, " ").trim() || uploadedName;
        }
        return `Certificate #${index + 1}`;
    }

    function renderPreview() {
        updateProgress();
        const d = appState.data;
        const pi = d.personal_info;
        const vis = d.section_visibility;

        el.a4Sheet.className = `a4-sheet template-${appState.template}`;

        const locationStr = [pi.city, pi.state, pi.country].map(s => (s || "").trim()).filter(Boolean).join(", ");
        const contactParts = [];
        if (pi.phone) contactParts.push(`Phone: ${escapeHtml(pi.phone)}`);
        if (pi.email) contactParts.push(`Email: ${escapeHtml(pi.email)}`);
        if (locationStr) contactParts.push(`Location: ${escapeHtml(locationStr)}`);

        const linkParts = [];
        if (pi.linkedin_url) linkParts.push(`LinkedIn: ${escapeHtml(pi.linkedin_url)}`);
        if (pi.github_url) linkParts.push(`GitHub: ${escapeHtml(pi.github_url)}`);
        if (pi.portfolio_url) linkParts.push(`Portfolio: ${escapeHtml(pi.portfolio_url)}`);

        let html = `
            <header class="rv-header">
                <div class="rv-header-main">
                    <h1 class="rv-name">${escapeHtml(pi.full_name || "Your Full Name")}</h1>
                    ${pi.job_title ? `<p class="rv-job-title">${escapeHtml(pi.job_title)}</p>` : ""}
                    ${contactParts.length ? `<p class="rv-contact-line">${contactParts.join("  |  ")}</p>` : ""}
                    ${linkParts.length ? `<p class="rv-contact-line">${linkParts.join("  |  ")}</p>` : ""}
                </div>
                ${appState.photoUrl && appState.template !== "ats" ? `
                    <div class="rv-photo-wrap">
                        <img class="rv-photo" src="${escapeHtml(appState.photoUrl)}" alt="Profile photo">
                    </div>
                ` : ""}
            </header>
        `;

        if (d.career_objective.trim()) {
            html += `<section class="rv-section">
                <h2 class="rv-section-title">Career Objective</h2>
                <p class="rv-text">${escapeHtml(d.career_objective)}</p>
            </section>`;
        }

        if (d.professional_summary.trim()) {
            html += `<section class="rv-section">
                <h2 class="rv-section-title">Professional Summary</h2>
                <p class="rv-text">${escapeHtml(d.professional_summary)}</p>
            </section>`;
        }

        const validEdu = d.education.filter(e =>
            e.qualification || e.institution || e.board_university || e.specialization || e.score || e.year_of_passing || e.expected_graduation_year || e.year_of_study
        );
        if (validEdu.length) {
            html += `<section class="rv-section"><h2 class="rv-section-title">Educational Qualifications</h2>`;
            validEdu.forEach(e => {
                const titleBits = [e.qualification || e.category, e.specialization].filter(Boolean).join(" — ");
                const yearBits = [];
                if (e.year_of_study) yearBits.push(`Year: ${e.year_of_study}`);
                if (e.year_of_passing) yearBits.push(`Passed: ${e.year_of_passing}`);
                else if (e.expected_graduation_year) yearBits.push(`Expected: ${e.expected_graduation_year}`);
                const subBits = [e.institution, e.board_university, e.score ? `CGPA / Percentage: ${e.score}` : ""].filter(Boolean);
                html += `<div class="rv-entry">
                    <div class="rv-entry-row">
                        <p class="rv-entry-title">${escapeHtml(titleBits || "Academic Qualification")}</p>
                        <span class="rv-entry-date">${escapeHtml(yearBits.join(" | "))}</span>
                    </div>
                    ${subBits.length ? `<p class="rv-entry-sub">${escapeHtml(subBits.join("  |  "))}</p>` : ""}
                </div>`;
            });
            html += `</section>`;
        }

        const techGroups = collectTechGroups();
        if (techGroups.length) {
            html += `<section class="rv-section"><h2 class="rv-section-title">Technical Skills</h2>`;
            techGroups.forEach(g => {
                html += `<p class="rv-text"><strong>${escapeHtml(g.label)}:</strong> ${escapeHtml(g.items.join(", "))}</p>`;
            });
            html += `</section>`;
        }

        const validProjs = d.projects.filter(p => p.name || p.description || p.technologies || p.key_features);
        if (validProjs.length) {
            html += `<section class="rv-section"><h2 class="rv-section-title">Projects</h2>`;
            validProjs.forEach(p => {
                const meta = [];
                if (p.technologies) meta.push(`Technologies: ${p.technologies}`);
                if (p.github_url) meta.push(`GitHub: ${p.github_url}`);
                if (p.live_demo_url) meta.push(`Live Demo: ${p.live_demo_url}`);
                html += `<div class="rv-entry">
                    <p class="rv-entry-title">${escapeHtml(p.name || "Project")}${p.role ? ` <span style="font-weight:400;color:#4b5563;">(${escapeHtml(p.role)})</span>` : ""}</p>
                    ${meta.length ? `<p class="rv-entry-sub">${escapeHtml(meta.join("  |  "))}</p>` : ""}
                    ${p.description ? `<p class="rv-text">${escapeHtml(p.description)}</p>` : ""}
                    ${p.key_features ? `<p class="rv-text" style="margin-bottom:1px;"><strong>Key Features:</strong></p>${bulletsHtml(p.key_features)}` : ""}
                    ${p.outcome ? `<p class="rv-text"><strong>Outcome:</strong> ${escapeHtml(p.outcome)}</p>` : ""}
                </div>`;
            });
            html += `</section>`;
        }

        const validExp = d.experience.filter(ex => ex.organization || ex.position || ex.description || ex.responsibilities);
        if (vis.experience !== false && validExp.length) {
            html += `<section class="rv-section"><h2 class="rv-section-title">Internships &amp; Work Experience</h2>`;
            validExp.forEach(ex => {
                const head = [ex.position || "Intern", ex.organization].filter(Boolean).join(" — ") + (ex.employment_type ? ` (${ex.employment_type})` : "");
                const dates = [ex.start_date, ex.end_date].filter(Boolean).join(" - ");
                html += `<div class="rv-entry">
                    <div class="rv-entry-row">
                        <p class="rv-entry-title">${escapeHtml(head)}</p>
                        <span class="rv-entry-date">${escapeHtml(dates)}</span>
                    </div>
                    ${ex.description ? `<p class="rv-text">${escapeHtml(ex.description)}</p>` : ""}
                    ${ex.responsibilities ? bulletsHtml(ex.responsibilities) : ""}
                </div>`;
            });
            html += `</section>`;
        }

        const validCerts = d.certifications.filter(c =>
            c.name || c.organization || c.completion_date || c.certificate_id || c.verification_url || c.file_name || c.file_id
        );
        if (validCerts.length) {
            html += `<section class="rv-section"><h2 class="rv-section-title">Certifications</h2>`;
            validCerts.forEach((c, certIndex) => {
                const meta = [];
                if (c.completion_date) meta.push(`Completed: ${c.completion_date}`);
                if (c.certificate_id) meta.push(`ID: ${c.certificate_id}`);
                if (c.verification_url) meta.push(`Verify: ${c.verification_url}`);
                if (c.file_id) meta.push(`Document: ${c.file_name || "Uploaded certificate"}`);
                html += `<div class="rv-entry">
                    <p class="rv-entry-title">${escapeHtml(certificateDisplayName(c, certIndex))}${c.organization ? ` — ${escapeHtml(c.organization)}` : ""}</p>
                    ${meta.length ? `<p class="rv-entry-sub">${escapeHtml(meta.join("  |  "))}</p>` : ""}
                </div>`;
            });
            html += `</section>`;
        }

        const validAch = d.achievements.filter(a => a.title || a.category || a.description);
        if (validAch.length) {
            html += `<section class="rv-section"><h2 class="rv-section-title">Achievements</h2><ul class="rv-bullets">`;
            validAch.forEach(a => {
                const head = [a.title || a.category, a.year ? `(${a.year})` : ""].filter(Boolean).join(" ");
                html += `<li><strong>${escapeHtml(head)}</strong>${a.description ? ` — ${escapeHtml(a.description)}` : ""}</li>`;
            });
            html += `</ul></section>`;
        }

        const softList = collectSoftSkills();
        if (softList.length) {
            html += `<section class="rv-section">
                <h2 class="rv-section-title">Soft Skills</h2>
                <p class="rv-text">${escapeHtml(softList.join(", "))}</p>
            </section>`;
        }

        const hobbyGroups = collectHobbies();
        if (hobbyGroups.length) {
            html += `<section class="rv-section"><h2 class="rv-section-title">Hobbies &amp; Interests</h2>`;
            hobbyGroups.forEach(g => {
                html += `<p class="rv-text"><strong>${escapeHtml(g.label)}:</strong> ${escapeHtml(g.items.join(", "))}</p>`;
            });
            html += `</section>`;
        }

        const validLangs = d.languages.filter(l => l.language && l.language.trim());
        if (validLangs.length) {
            html += `<section class="rv-section">
                <h2 class="rv-section-title">Languages Known</h2>
                <p class="rv-text">${validLangs.map(l => `${escapeHtml(l.language)} (${escapeHtml(l.proficiency || "Basic")})`).join(", ")}</p>
            </section>`;
        }

        const validExtra = d.extracurricular.filter(ex => ex.title || ex.organization || ex.description);
        if (validExtra.length) {
            html += `<section class="rv-section"><h2 class="rv-section-title">Extracurricular Activities</h2><ul class="rv-bullets">`;
            validExtra.forEach(ex => {
                const head = `${ex.title || ex.category}${ex.category && ex.title ? ` [${ex.category}]` : ""}${ex.organization ? ` — ${ex.organization}` : ""}${ex.year ? ` (${ex.year})` : ""}`;
                html += `<li><strong>${escapeHtml(head)}</strong>${ex.description ? `: ${escapeHtml(ex.description)}` : ""}</li>`;
            });
            html += `</ul></section>`;
        }

        const pd = d.personal_details;
        const pdVisibility = d.personal_detail_visibility || {};
        const pdRows = [
            ["Date of Birth", formatDateForResume(pd.date_of_birth), pdVisibility.date_of_birth === true],
            ["Gender", pd.gender, pdVisibility.gender === true],
            ["Marital Status", pd.marital_status, pdVisibility.marital_status === true],
            ["Nationality", pd.nationality, pdVisibility.nationality !== false],
            ["Current Location", pd.current_location, pdVisibility.current_location !== false],
            ["Additional Portfolio", pd.additional_portfolio_url, pdVisibility.additional_portfolio_url !== false]
        ].filter(([, value, include]) => include && String(value || "").trim());
        if (vis.personal_details !== false && pdRows.length) {
            html += `<section class="rv-section"><h2 class="rv-section-title">Personal Details</h2>`;
            pdRows.forEach(([k, v]) => {
                html += `<p class="rv-text"><strong>${escapeHtml(k)}:</strong> ${escapeHtml(v)}</p>`;
            });
            html += `</section>`;
        }

        const decl = d.declaration;
        if (vis.declaration !== false && (decl.text || decl.place || decl.date || decl.signature_name)) {
            html += `<section class="rv-section"><h2 class="rv-section-title">Declaration</h2>
                ${decl.text ? `<p class="rv-text">${escapeHtml(decl.text)}</p>` : ""}
                <div class="rv-decl-footer">
                    <div>
                        ${decl.place ? `<div>Place: ${escapeHtml(decl.place)}</div>` : ""}
                        ${decl.date ? `<div>Date: ${escapeHtml(decl.date)}</div>` : ""}
                    </div>
                    <div><strong>${escapeHtml(decl.signature_name || "")}</strong></div>
                </div>
            </section>`;
        }

        el.a4Sheet.innerHTML = html;
        requestAnimationFrame(updateA4ScaleAndPageGuides);
    }

    function updateA4ScaleAndPageGuides() {
        const sheet = el.a4Sheet;
        const frame = el.a4ScaleFrame;
        const viewport = el.a4Viewport;
        if (!sheet || !frame || !viewport) return;

        // Remove old page guides before measuring
        sheet.querySelectorAll(".a4-page-guide").forEach(g => g.remove());

        const naturalWidth = sheet.offsetWidth || 794; // 210mm at 96dpi ~ 793.7px
        const naturalHeight = sheet.scrollHeight || 1123;
        const pageHeightPx = naturalWidth * (297 / 210);

        const pages = Math.max(1, Math.ceil((naturalHeight - 4) / pageHeightPx));
        for (let p = 1; p < pages; p++) {
            const guide = document.createElement("div");
            guide.className = "a4-page-guide";
            guide.style.top = `${Math.round(p * pageHeightPx)}px`;
            guide.innerHTML = `<span>Page ${p + 1}</span>`;
            sheet.appendChild(guide);
        }

        const availableW = Math.max(240, viewport.clientWidth - 28);
        let scale = 1;
        if (appState.zoomMode === "fit") {
            scale = Math.min(1, availableW / naturalWidth);
        } else {
            scale = parseFloat(appState.zoomMode) || 1;
        }

        sheet.style.transform = `scale(${scale})`;
        frame.style.width = `${Math.round(naturalWidth * scale)}px`;
        frame.style.height = `${Math.round(naturalHeight * scale)}px`;
    }

    function updateTemplateButtons() {
        document.querySelectorAll(".rb-tmpl-btn").forEach(btn => {
            btn.classList.toggle("active", btn.dataset.template === appState.template);
        });
        if (appState.template === "ats") {
            el.previewNote.textContent = "A4 Portrait (210 × 297 mm) • Pure White • ATS-Friendly omits photo for strict parser compatibility";
        } else {
            el.previewNote.textContent = "A4 Portrait (210 × 297 mm) • Pure White Background • Updates live as you type";
        }
    }

    // ----------------- API Persistence (Save / Draft / Delete / PDF) -----------------

    function cleanDataForSave() {
        const clone = JSON.parse(JSON.stringify(appState.data));
        ["education", "projects", "experience", "certifications", "achievements", "extracurricular"].forEach(k => {
            if (Array.isArray(clone[k])) {
                clone[k].forEach(item => {
                    if (item && typeof item === "object") delete item._collapsed;
                });
            }
        });
        return clone;
    }

    async function saveResume(isDraft) {
        const title = (el.titleInput.value || "").trim() || "My Resume";
        appState.title = title;
        appState.isDraft = Boolean(isDraft);

        const body = {
            title,
            template: appState.template,
            is_draft: Boolean(isDraft),
            photo_file_id: appState.photoFileId,
            data: cleanDataForSave()
        };

        const url = appState.activeResumeId ? `/api/resumes/${appState.activeResumeId}` : "/api/resumes";
        const method = appState.activeResumeId ? "PUT" : "POST";

        try {
            const res = await fetch(url, {
                method,
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body)
            });
            const json = await res.json();
            if (!res.ok || !json.success) {
                showToast(json.message || "Could not save resume.", "error");
                return;
            }
            const saved = json.resume;
            appState.activeResumeId = saved.id;
            appState.isDraft = Boolean(saved.is_draft);
            const idx = appState.resumes.findIndex(r => r.id === saved.id);
            if (idx >= 0) appState.resumes[idx] = saved;
            else appState.resumes.unshift(saved);

            renderResumeSelector();
            showToast(isDraft ? "Draft saved to your account." : "Resume saved successfully!", "success");
        } catch (err) {
            showToast("Network error while saving resume.", "error");
        }
    }

    async function deleteActiveResume() {
        if (!appState.activeResumeId) {
            loadResumeIntoEditor(null);
            showToast("Cleared unsaved resume.", "info");
            return;
        }
        if (!confirm("Delete this saved resume and its uploaded files?")) return;
        try {
            const res = await fetch(`/api/resumes/${appState.activeResumeId}`, { method: "DELETE" });
            const json = await res.json();
            if (!res.ok || !json.success) {
                showToast(json.message || "Could not delete resume.", "error");
                return;
            }
            appState.resumes = appState.resumes.filter(r => r.id !== appState.activeResumeId);
            loadResumeIntoEditor(appState.resumes[0] || null);
            showToast("Resume deleted.", "info");
        } catch (err) {
            showToast("Network error while deleting resume.", "error");
        }
    }

    async function downloadPdf() {
        showToast("Generating A4 PDF...", "info");
        try {
            const res = await fetch("/api/resume/pdf", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    title: (el.titleInput.value || "").trim() || "CareerAI_Resume",
                    template: appState.template,
                    photo_file_id: appState.photoFileId,
                    data: cleanDataForSave()
                })
            });
            if (!res.ok) {
                showToast("Could not generate PDF.", "error");
                return;
            }
            const blob = await res.blob();
            const disp = res.headers.get("Content-Disposition") || "";
            const match = disp.match(/filename="?([^"]+)"?/i);
            const filename = match ? match[1] : "CareerAI_Resume.pdf";

            const url = URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = url;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            a.remove();
            setTimeout(() => URL.revokeObjectURL(url), 1500);
            showToast(`Downloaded ${filename}`, "success");
        } catch (err) {
            showToast("Failed to download PDF.", "error");
        }
    }

    // ----------------- Event Wiring -----------------

    function bindScalarInput(id, setter) {
        const ctrl = document.getElementById(id);
        if (!ctrl) return;
        const update = e => {
            setter(e.target.value);
            renderPreview();
        };
        ctrl.addEventListener("input", update);
        if (ctrl.tagName === "SELECT") ctrl.addEventListener("change", update);
    }

    function wireEvents() {
        el.alertClose.addEventListener("click", hideToast);

        // Top bar actions
        document.getElementById("saveDraftBtn").addEventListener("click", () => saveResume(true));
        document.getElementById("saveResumeBtn").addEventListener("click", () => saveResume(false));
        document.getElementById("downloadPdfBtn").addEventListener("click", downloadPdf);
        document.getElementById("printResumeBtn").addEventListener("click", () => window.print());

        // Management bar
        el.selector.addEventListener("change", e => {
            const id = parseInt(e.target.value, 10);
            const found = appState.resumes.find(r => r.id === id) || null;
            loadResumeIntoEditor(found);
        });
        el.titleInput.addEventListener("input", e => {
            appState.title = e.target.value;
        });
        document.getElementById("newResumeBtn").addEventListener("click", () => {
            loadResumeIntoEditor(null);
            showToast("Started a fresh resume.", "info");
        });
        document.getElementById("deleteResumeBtn").addEventListener("click", deleteActiveResume);

        // Mobile tabs
        document.querySelectorAll("[data-mobile-tab]").forEach(btn => {
            btn.addEventListener("click", () => {
                const mode = btn.dataset.mobileTab;
                el.workspace.dataset.mobileView = mode;
                document.querySelectorAll("[data-mobile-tab]").forEach(b => b.classList.toggle("active", b === btn));
                if (mode === "preview") requestAnimationFrame(updateA4ScaleAndPageGuides);
            });
        });

        // Section jump pills
        document.querySelectorAll("[data-jump]").forEach(btn => {
            btn.addEventListener("click", () => {
                document.querySelectorAll("[data-jump]").forEach(b => b.classList.toggle("active", b === btn));
                const target = document.getElementById(btn.dataset.jump);
                if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
            });
        });

        // Template switcher
        document.querySelectorAll(".rb-tmpl-btn").forEach(btn => {
            btn.addEventListener("click", () => {
                appState.template = btn.dataset.template;
                updateTemplateButtons();
                renderPreview();
            });
        });

        // Zoom controls
        document.querySelectorAll(".rb-zoom-btn").forEach(btn => {
            btn.addEventListener("click", () => {
                appState.zoomMode = btn.dataset.zoom;
                document.querySelectorAll(".rb-zoom-btn").forEach(b => b.classList.toggle("active", b === btn));
                updateA4ScaleAndPageGuides();
            });
        });

        // Photo upload / remove
        el.uploadPhotoBtn.addEventListener("click", () => el.photoInput.click());
        el.photoInput.addEventListener("change", async e => {
            const file = e.target.files[0];
            if (!file) return;
            const lower = file.name.toLowerCase();
            if (![".jpg", ".jpeg", ".png"].some(ext => lower.endsWith(ext))) {
                showToast("Profile photo must be JPG, JPEG, or PNG.", "error");
                el.photoInput.value = "";
                return;
            }
            if (file.size > PHOTO_MAX_BYTES) {
                showToast("Profile photo must be 2 MB or smaller.", "error");
                el.photoInput.value = "";
                return;
            }

            // Immediate preview while uploading
            const prevUrl = appState.photoUrl;
            const prevId = appState.photoFileId;
            const localPreviewUrl = URL.createObjectURL(file);
            appState.photoUrl = localPreviewUrl;
            syncPhotoUI();
            renderPreview();

            const fd = new FormData();
            fd.append("photo", file);
            if (appState.activeResumeId) fd.append("resume_id", String(appState.activeResumeId));

            try {
                const res = await fetch("/api/resume/photo", { method: "POST", body: fd });
                const json = await res.json();
                URL.revokeObjectURL(localPreviewUrl);
                if (!res.ok || !json.success) {
                    appState.photoUrl = prevUrl;
                    appState.photoFileId = prevId;
                    syncPhotoUI();
                    renderPreview();
                    showToast(json.message || "Photo upload failed.", "error");
                    return;
                }
                appState.photoFileId = json.file.id;
                appState.photoUrl = json.file.preview_url;
                syncPhotoUI();
                renderPreview();
                showToast("Profile photo uploaded!", "success");
            } catch (err) {
                URL.revokeObjectURL(localPreviewUrl);
                appState.photoUrl = prevUrl;
                appState.photoFileId = prevId;
                syncPhotoUI();
                renderPreview();
                showToast("Network error uploading photo.", "error");
            } finally {
                el.photoInput.value = "";
            }
        });

        el.removePhotoBtn.addEventListener("click", async () => {
            if (appState.photoFileId) {
                await fetch(`/api/resume/files/${appState.photoFileId}`, { method: "DELETE" }).catch(() => {});
            }
            appState.photoFileId = null;
            appState.photoUrl = null;
            syncPhotoUI();
            renderPreview();
            showToast("Profile photo removed.", "info");
        });

        // Scalar bindings
        const pi = () => appState.data.personal_info;
        bindScalarInput("piFullName", v => { pi().full_name = v; });
        bindScalarInput("piJobTitle", v => { pi().job_title = v; });
        bindScalarInput("piPhone", v => { pi().phone = v; });
        bindScalarInput("piEmail", v => { pi().email = v; });
        bindScalarInput("piCity", v => { pi().city = v; });
        bindScalarInput("piState", v => { pi().state = v; });
        bindScalarInput("piCountry", v => { pi().country = v; });
        bindScalarInput("piLinkedin", v => { pi().linkedin_url = v; });
        bindScalarInput("piGithub", v => { pi().github_url = v; });
        bindScalarInput("piPortfolio", v => { pi().portfolio_url = v; });

        bindScalarInput("careerObjective", v => { appState.data.career_objective = v; });
        bindScalarInput("professionalSummary", v => { appState.data.professional_summary = v; });

        bindScalarInput("pdDateOfBirth", v => { appState.data.personal_details.date_of_birth = v; });
        bindScalarInput("pdGender", v => { appState.data.personal_details.gender = v; });
        bindScalarInput("pdMaritalStatus", v => { appState.data.personal_details.marital_status = v; });
        bindScalarInput("pdNationality", v => { appState.data.personal_details.nationality = v; });
        bindScalarInput("pdCurrentLocation", v => { appState.data.personal_details.current_location = v; });
        bindScalarInput("pdAdditionalPortfolio", v => { appState.data.personal_details.additional_portfolio_url = v; });

        [
            ["pdShowDateOfBirth", "date_of_birth"],
            ["pdShowGender", "gender"],
            ["pdShowMaritalStatus", "marital_status"],
            ["pdShowNationality", "nationality"],
            ["pdShowCurrentLocation", "current_location"],
            ["pdShowAdditionalPortfolio", "additional_portfolio_url"]
        ].forEach(([id, key]) => {
            document.getElementById(id).addEventListener("change", e => {
                appState.data.personal_detail_visibility[key] = e.target.checked;
                renderPreview();
            });
        });

        bindScalarInput("declText", v => { appState.data.declaration.text = v; });
        bindScalarInput("declPlace", v => { appState.data.declaration.place = v; });
        bindScalarInput("declDate", v => { appState.data.declaration.date = v; });
        bindScalarInput("declSignature", v => { appState.data.declaration.signature_name = v; });

        document.getElementById("fillStandardDeclBtn").addEventListener("click", () => {
            const text = "I hereby declare that all the details furnished above are true and accurate to the best of my knowledge and belief.";
            appState.data.declaration.text = text;
            if (!appState.data.declaration.signature_name && appState.data.personal_info.full_name) {
                appState.data.declaration.signature_name = appState.data.personal_info.full_name;
            }
            syncScalarFields();
            renderPreview();
        });

        document.getElementById("toggleExperience").addEventListener("change", e => {
            appState.data.section_visibility.experience = e.target.checked;
            renderPreview();
        });
        document.getElementById("togglePersonalDetails").addEventListener("change", e => {
            appState.data.section_visibility.personal_details = e.target.checked;
            renderPreview();
        });
        document.getElementById("toggleDeclaration").addEventListener("change", e => {
            appState.data.section_visibility.declaration = e.target.checked;
            renderPreview();
        });

        // Add buttons for repeatable sections
        document.getElementById("addEducationBtn").addEventListener("click", () => {
            appState.data.education.push({
                category: EDU_CATEGORIES[0],
                qualification: "",
                institution: "",
                board_university: "",
                specialization: "",
                year_of_study: "",
                year_of_passing: "",
                expected_graduation_year: "",
                score: ""
            });
            renderEducationList();
            renderPreview();
        });

        document.getElementById("addProjectBtn").addEventListener("click", () => {
            appState.data.projects.push({
                name: "",
                description: "",
                technologies: "",
                role: "",
                key_features: "",
                outcome: "",
                github_url: "",
                live_demo_url: ""
            });
            renderProjectsList();
            renderPreview();
        });

        document.getElementById("addExperienceBtn").addEventListener("click", () => {
            appState.data.experience.push({
                organization: "",
                position: "",
                employment_type: "Internship",
                start_date: "",
                end_date: "",
                responsibilities: "",
                description: ""
            });
            renderExperienceList();
            renderPreview();
        });

        document.getElementById("addCertBtn").addEventListener("click", () => {
            appState.data.certifications.push({
                name: "",
                organization: "",
                completion_date: "",
                certificate_id: "",
                verification_url: "",
                file_id: null,
                file_name: null,
                file_mime: null,
                file_size: null
            });
            renderCertificationsList();
            renderPreview();
        });

        document.getElementById("addAchievementBtn").addEventListener("click", () => {
            appState.data.achievements.push({
                title: "",
                category: "Award",
                year: "",
                description: ""
            });
            renderAchievementsList();
            renderPreview();
        });

        document.getElementById("addLanguageBtn").addEventListener("click", () => {
            appState.data.languages.push({
                language: "",
                proficiency: "Fluent"
            });
            renderLanguagesList();
            renderPreview();
        });

        document.getElementById("addExtraBtn").addEventListener("click", () => {
            appState.data.extracurricular.push({
                category: EXTRACURRICULAR_CATEGORIES[0],
                title: "",
                organization: "",
                year: "",
                description: ""
            });
            renderExtracurricularList();
            renderPreview();
        });

        // Modal close
        el.certModalClose.addEventListener("click", () => {
            el.certModalBackdrop.classList.remove("open");
            el.certModalBody.innerHTML = "";
        });
        el.certModalBackdrop.addEventListener("click", e => {
            if (e.target === el.certModalBackdrop) {
                el.certModalBackdrop.classList.remove("open");
                el.certModalBody.innerHTML = "";
            }
        });

        // Resize observer for responsive A4 scaling
        if (window.ResizeObserver) {
            const ro = new ResizeObserver(() => updateA4ScaleAndPageGuides());
            ro.observe(el.a4Viewport);
        } else {
            window.addEventListener("resize", updateA4ScaleAndPageGuides);
        }
    }

    // Boot
    wireEvents();
    if (appState.resumes.length > 0) {
        loadResumeIntoEditor(appState.resumes[0]);
    } else {
        loadResumeIntoEditor(null);
    }
})();
