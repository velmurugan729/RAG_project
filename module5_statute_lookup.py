"""
module5_statute_lookup.py — Module 5: Statute Lookup
------------------------------------------------------
Direct lookup of Indian legal provisions by section/article number or keyword.
Covers: BNS, IPC, CrPC/BNSS, IT Act, Constitution, POCSO, NDPS, Companies Act,
Consumer Protection Act, RTI, GST, Negotiable Instruments Act, and more.
"""

import re

# ── Master statute dictionary ─────────────────────────────────────────────────
STATUTES: dict = {

    # ── Bharatiya Nyaya Sanhita (BNS) 2023 ────────────────────────────────
    "bns 3":   {"act": "BNS 2023", "title": "Section 3 — Common Intention", "description": "If a criminal act is done by several persons in furtherance of the common intention of all, each of such persons is liable for that act as if it were done by him alone.", "ipc_equivalent": "IPC 34"},
    "bns 45":  {"act": "BNS 2023", "title": "Section 45 — Abetment", "description": "A person abets the doing of a thing who instigates, conspires, or intentionally aids another in doing that thing.", "ipc_equivalent": "IPC 107"},
    "bns 61":  {"act": "BNS 2023", "title": "Section 61 — Criminal Conspiracy", "description": "When two or more persons agree to do, or cause to be done, an illegal act or legal act by illegal means, is a criminal conspiracy.", "ipc_equivalent": "IPC 120B"},
    "bns 63":  {"act": "BNS 2023", "title": "Section 63 — Rape", "description": "Sexual intercourse without consent or under coercion. Punishable with rigorous imprisonment for not less than 10 years, extendable to life, with fine.", "ipc_equivalent": "IPC 376"},
    "bns 74":  {"act": "BNS 2023", "title": "Section 74 — Assault on Woman", "description": "Assault or use of criminal force on a woman with intent to outrage her modesty. Punishable with imprisonment up to 5 years and fine.", "ipc_equivalent": "IPC 354"},
    "bns 80":  {"act": "BNS 2023", "title": "Section 80 — Dowry Death", "description": "Death of a woman caused by burns, bodily injury within 7 years of marriage in connection with dowry demands. Punishable with min. 7 years to life imprisonment.", "ipc_equivalent": "IPC 304B"},
    "bns 85":  {"act": "BNS 2023", "title": "Section 85 — Cruelty by Husband/Relatives", "description": "Husband or relative of husband subjecting a woman to cruelty. Punishable with up to 3 years and fine.", "ipc_equivalent": "IPC 498A"},
    "bns 103": {"act": "BNS 2023", "title": "Section 103 — Murder", "description": "Whoever commits murder shall be punished with death or imprisonment for life, and shall also be liable to fine.", "ipc_equivalent": "IPC 302"},
    "bns 105": {"act": "BNS 2023", "title": "Section 105 — Culpable Homicide", "description": "Culpable homicide not amounting to murder. Punishable with imprisonment for life or up to 10 years and fine.", "ipc_equivalent": "IPC 304"},
    "bns 106": {"act": "BNS 2023", "title": "Section 106 — Causing Death by Negligence", "description": "Causing death by doing a rash or negligent act not amounting to culpable homicide. Punishable up to 5 years and fine.", "ipc_equivalent": "IPC 304A"},
    "bns 108": {"act": "BNS 2023", "title": "Section 108 — Abetment of Suicide", "description": "Abetting the commission of suicide. If the person is a child or person of unsound mind, punishable up to 10 years and fine.", "ipc_equivalent": "IPC 306"},
    "bns 109": {"act": "BNS 2023", "title": "Section 109 — Attempt to Murder", "description": "Whoever attempts to commit murder. Punishable with imprisonment up to 10 years and fine; if hurt caused, up to life imprisonment.", "ipc_equivalent": "IPC 307"},
    "bns 115": {"act": "BNS 2023", "title": "Section 115 — Voluntarily Causing Hurt", "description": "Causing bodily pain, disease or infirmity to a person voluntarily. Punishable with imprisonment up to 1 year or fine or both.", "ipc_equivalent": "IPC 323"},
    "bns 137": {"act": "BNS 2023", "title": "Section 137 — Kidnapping", "description": "Kidnapping from India or from lawful guardianship. Punishable with imprisonment up to 7 years and fine.", "ipc_equivalent": "IPC 363"},
    "bns 152": {"act": "BNS 2023", "title": "Section 152 — Acts Endangering Sovereignty", "description": "Whoever excites or attempts to excite feelings of enmity or contempt against the Government of India. Replaces IPC 124A (Sedition).", "ipc_equivalent": "IPC 124A"},
    "bns 189": {"act": "BNS 2023", "title": "Section 189 — Unlawful Assembly", "description": "Assembly of five or more persons with common object to commit an offence is an unlawful assembly.", "ipc_equivalent": "IPC 141"},
    "bns 281": {"act": "BNS 2023", "title": "Section 281 — Rash Driving", "description": "Driving or riding a vehicle on a public way in a rash or negligent manner. Punishable up to 6 months or fine.", "ipc_equivalent": "IPC 279"},
    "bns 303": {"act": "BNS 2023", "title": "Section 303 — Theft", "description": "Whoever commits theft shall be punished with rigorous imprisonment up to 3 years, or fine, or both.", "ipc_equivalent": "IPC 378/379"},
    "bns 309": {"act": "BNS 2023", "title": "Section 309 — Robbery", "description": "Theft or extortion with voluntary causing of hurt/death. Punishable with rigorous imprisonment up to 10 years and fine.", "ipc_equivalent": "IPC 390"},
    "bns 310": {"act": "BNS 2023", "title": "Section 310 — Dacoity", "description": "Five or more persons conjointly commit robbery. Punishable with rigorous imprisonment for life or up to 10 years and fine.", "ipc_equivalent": "IPC 391"},
    "bns 316": {"act": "BNS 2023", "title": "Section 316 — Cheating", "description": "Whoever cheats another person shall be punished with imprisonment up to 3 years, or fine, or both. Online fraud, payment fraud, identity fraud all covered.", "ipc_equivalent": "IPC 420"},
    "bns 324": {"act": "BNS 2023", "title": "Section 324 — Mischief", "description": "Whoever commits mischief causing loss or damage. Punishable up to 6 months or fine or both.", "ipc_equivalent": "IPC 425"},
    "bns 329": {"act": "BNS 2023", "title": "Section 329 — Criminal Trespass", "description": "Entering or remaining on property to commit an offence or to intimidate/insult. Punishable up to 3 months or fine or both.", "ipc_equivalent": "IPC 441"},
    "bns 336": {"act": "BNS 2023", "title": "Section 336 — Forgery", "description": "Making a false document or false electronic record with intent to cause damage or injury. Punishable up to 2 years and fine.", "ipc_equivalent": "IPC 463"},
    "bns 351": {"act": "BNS 2023", "title": "Section 351 — Criminal Intimidation", "description": "Threatening another with injury to their person, reputation, or property to cause alarm. Punishable up to 2 years, or 7 years if threat of death.", "ipc_equivalent": "IPC 506"},
    "bns 356": {"act": "BNS 2023", "title": "Section 356 — Defamation", "description": "Making or publishing imputation concerning any person intending to harm reputation. Punishable up to 2 years and fine.", "ipc_equivalent": "IPC 499"},

    # ── Indian Penal Code (IPC) 1860 ───────────────────────────────────────
    "ipc 34":   {"act": "IPC 1860", "title": "Section 34 — Common Intention", "description": "Acts done by several persons in furtherance of common intention. Each person liable as if the act were done by him alone.", "bns_equivalent": "BNS 3"},
    "ipc 107":  {"act": "IPC 1860", "title": "Section 107 — Abetment", "description": "A person abets doing of a thing who instigates, conspires, or intentionally aids. Synonymous with encouraging or facilitating a crime.", "bns_equivalent": "BNS 45"},
    "ipc 120b": {"act": "IPC 1860", "title": "Section 120B — Criminal Conspiracy", "description": "Agreement between two or more persons to commit an offence punishable with death or life imprisonment. Punishable with rigorous imprisonment for life.", "bns_equivalent": "BNS 61"},
    "ipc 124a": {"act": "IPC 1860", "title": "Section 124A — Sedition", "description": "Whoever brings or excites disaffection towards the Government established by law. Now replaced by BNS Section 152.", "bns_equivalent": "BNS 152"},
    "ipc 302":  {"act": "IPC 1860", "title": "Section 302 — Murder", "description": "Punishment for murder: death or imprisonment for life, and fine. Now replaced by BNS Section 103.", "bns_equivalent": "BNS 103"},
    "ipc 304":  {"act": "IPC 1860", "title": "Section 304 — Culpable Homicide", "description": "Culpable homicide not amounting to murder. Life imprisonment or up to 10 years.", "bns_equivalent": "BNS 105"},
    "ipc 304a": {"act": "IPC 1860", "title": "Section 304A — Death by Negligence", "description": "Causing death by rash or negligent act. Punishable up to 2 years or fine or both.", "bns_equivalent": "BNS 106"},
    "ipc 304b": {"act": "IPC 1860", "title": "Section 304B — Dowry Death", "description": "Death of woman within 7 years of marriage under dowry demand circumstances. Minimum 7 years.", "bns_equivalent": "BNS 80"},
    "ipc 306":  {"act": "IPC 1860", "title": "Section 306 — Abetment of Suicide", "description": "Abetting commission of suicide. Punishable up to 10 years and fine.", "bns_equivalent": "BNS 108"},
    "ipc 307":  {"act": "IPC 1860", "title": "Section 307 — Attempt to Murder", "description": "Attempt to commit murder. Punishable up to 10 years; if hurt caused, life imprisonment.", "bns_equivalent": "BNS 109"},
    "ipc 323":  {"act": "IPC 1860", "title": "Section 323 — Voluntarily Causing Hurt", "description": "Causing bodily pain or injury voluntarily. Punishable up to 1 year or fine up to Rs.1000.", "bns_equivalent": "BNS 115"},
    "ipc 354":  {"act": "IPC 1860", "title": "Section 354 — Assault on Woman", "description": "Assault or criminal force to outrage modesty of a woman. Punishable up to 2 years.", "bns_equivalent": "BNS 74"},
    "ipc 363":  {"act": "IPC 1860", "title": "Section 363 — Kidnapping", "description": "Kidnapping from India or from lawful guardianship. Punishable up to 7 years and fine.", "bns_equivalent": "BNS 137"},
    "ipc 376":  {"act": "IPC 1860", "title": "Section 376 — Rape", "description": "Punishment for rape: not less than 10 years, may extend to life imprisonment and fine.", "bns_equivalent": "BNS 63"},
    "ipc 378":  {"act": "IPC 1860", "title": "Section 378 — Theft", "description": "Dishonestly taking movable property out of possession of another without consent.", "bns_equivalent": "BNS 303"},
    "ipc 390":  {"act": "IPC 1860", "title": "Section 390 — Robbery", "description": "Theft or extortion with voluntary causing of hurt or wrongful restraint.", "bns_equivalent": "BNS 309"},
    "ipc 391":  {"act": "IPC 1860", "title": "Section 391 — Dacoity", "description": "Five or more persons conjointly commit or attempt robbery.", "bns_equivalent": "BNS 310"},
    "ipc 406":  {"act": "IPC 1860", "title": "Section 406 — Criminal Breach of Trust", "description": "Dishonest misappropriation or conversion of property entrusted to the accused.", "bns_equivalent": "BNS 316"},
    "ipc 420":  {"act": "IPC 1860", "title": "Section 420 — Cheating", "description": "Cheating with dishonest inducement for delivery of property or alteration of a document. Punishable up to 7 years. Covers online fraud and payment scams.", "bns_equivalent": "BNS 316"},
    "ipc 463":  {"act": "IPC 1860", "title": "Section 463 — Forgery", "description": "Making a false document with intent to cause damage or injury or commit fraud.", "bns_equivalent": "BNS 336"},
    "ipc 494":  {"act": "IPC 1860", "title": "Section 494 — Bigamy", "description": "Marrying again during lifetime of husband or wife. Punishable up to 7 years and fine.", "bns_equivalent": "BNS 82"},
    "ipc 498a": {"act": "IPC 1860", "title": "Section 498A — Cruelty by Husband", "description": "Husband or relative subjecting wife to cruelty. Punishable up to 3 years and fine.", "bns_equivalent": "BNS 85"},
    "ipc 499":  {"act": "IPC 1860", "title": "Section 499 — Defamation", "description": "Making or publishing any imputation concerning a person intending to harm reputation.", "bns_equivalent": "BNS 356"},
    "ipc 506":  {"act": "IPC 1860", "title": "Section 506 — Criminal Intimidation", "description": "Threatening another with injury to cause alarm or coerce. Punishable up to 7 years.", "bns_equivalent": "BNS 351"},

    # ── CrPC / BNSS ────────────────────────────────────────────────────────
    "crpc 41":  {"act": "CrPC 1973", "title": "Section 41 — Arrest Without Warrant", "description": "Police may arrest without warrant a person involved in a cognizable offence. Now under BNSS Section 35.", "bns_equivalent": "BNSS 35"},
    "crpc 167": {"act": "CrPC 1973", "title": "Section 167 — Remand", "description": "When an accused cannot be tried within 24 hours, the magistrate may authorise detention up to 15 days police custody and 60/90 days judicial custody.", "bns_equivalent": "BNSS 187"},
    "crpc 438": {"act": "CrPC 1973", "title": "Section 438 — Anticipatory Bail", "description": "Application for bail before arrest. High Court or Sessions Court may direct release on bail if arrested for a non-bailable offence. No automatic expiry of protection.", "bns_equivalent": "BNSS 482"},
    "crpc 439": {"act": "CrPC 1973", "title": "Section 439 — Special Powers (Bail)", "description": "High Court or Sessions Court may admit to bail or reduce bail conditions imposed by lower court.", "bns_equivalent": "BNSS 483"},
    "bnss 482": {"act": "BNSS 2023", "title": "Section 482 — Anticipatory Bail", "description": "Replaces CrPC Section 438. Direction for bail to a person apprehending arrest. Protection continues after filing of chargesheet.", "ipc_equivalent": "CrPC 438"},

    # ── Information Technology Act 2000 ────────────────────────────────────
    "it act 43":  {"act": "IT Act 2000", "title": "Section 43 — Penalty for Damage to Computer", "description": "Unauthorised access, downloading, introduction of computer contaminant. Penalty up to Rs. 1 crore by way of compensation.", "ipc_equivalent": None},
    "it act 66":  {"act": "IT Act 2000", "title": "Section 66 — Computer Related Offences", "description": "Dishonestly or fraudulently doing any act falling under Section 43. Punishable with imprisonment up to 3 years or fine up to Rs. 5 lakh or both.", "ipc_equivalent": None},
    "it act 66a": {"act": "IT Act 2000", "title": "Section 66A — Offensive Messages (STRUCK DOWN)", "description": "Struck down as unconstitutional by Supreme Court in Shreya Singhal v. Union of India (2015). Cannot be invoked for online speech.", "ipc_equivalent": None},
    "it act 66b": {"act": "IT Act 2000", "title": "Section 66B — Receiving Stolen Computer Resource", "description": "Dishonestly receiving stolen computer resource or communication device. Up to 3 years imprisonment or fine up to Rs. 1 lakh.", "ipc_equivalent": None},
    "it act 66c": {"act": "IT Act 2000", "title": "Section 66C — Identity Theft", "description": "Fraudulently using electronic signature, password, or unique identification feature of another. Punishable with 3 years and fine up to Rs. 1 lakh.", "ipc_equivalent": None},
    "it act 66d": {"act": "IT Act 2000", "title": "Section 66D — Cheating by Impersonation", "description": "Cheating by personating via communication device. Punishable with 3 years and fine up to Rs. 1 lakh.", "ipc_equivalent": "IPC 420"},
    "it act 67":  {"act": "IT Act 2000", "title": "Section 67 — Obscene Material Online", "description": "Publishing or transmitting obscene material in electronic form. Up to 3 years and fine Rs. 5 lakh (first conviction).", "ipc_equivalent": None},
    "it act 72":  {"act": "IT Act 2000", "title": "Section 72 — Breach of Confidentiality", "description": "Unauthorised disclosure of information accessed in official capacity. Punishable with 2 years or fine Rs. 1 lakh or both.", "ipc_equivalent": None},

    # ── Constitution of India ──────────────────────────────────────────────
    "article 12":  {"act": "Constitution of India", "title": "Article 12 — Definition of State", "description": "State includes the Government and Parliament of India, Government and Legislature of each state, and all local and other authorities within India.", "ipc_equivalent": None},
    "article 13":  {"act": "Constitution of India", "title": "Article 13 — Laws Inconsistent with Fundamental Rights", "description": "All laws inconsistent with or in derogation of fundamental rights shall be void. Includes pre-constitution laws.", "ipc_equivalent": None},
    "article 14":  {"act": "Constitution of India", "title": "Article 14 — Equality Before Law", "description": "The State shall not deny to any person equality before the law or the equal protection of the laws within India.", "ipc_equivalent": None},
    "article 15":  {"act": "Constitution of India", "title": "Article 15 — Prohibition of Discrimination", "description": "State shall not discriminate against any citizen on grounds of religion, race, caste, sex or place of birth.", "ipc_equivalent": None},
    "article 16":  {"act": "Constitution of India", "title": "Article 16 — Equality in Public Employment", "description": "Equality of opportunity in matters of public employment. No discrimination on grounds of religion, race, caste, sex, descent, place of birth or residence.", "ipc_equivalent": None},
    "article 17":  {"act": "Constitution of India", "title": "Article 17 — Abolition of Untouchability", "description": "Untouchability is abolished and its practice in any form is forbidden. Enforcement of any disability arising out of untouchability is an offence.", "ipc_equivalent": None},
    "article 19":  {"act": "Constitution of India", "title": "Article 19 — Freedom of Speech and Expression", "description": "All citizens have the right to freedom of speech and expression, assembly, association, movement, residence, and right to practise any profession.", "ipc_equivalent": None},
    "article 20":  {"act": "Constitution of India", "title": "Article 20 — Protection Against Conviction", "description": "No person shall be convicted of any offence except for violation of law in force at time of commission. No double jeopardy. No self-incrimination.", "ipc_equivalent": None},
    "article 21":  {"act": "Constitution of India", "title": "Article 21 — Right to Life and Liberty", "description": "No person shall be deprived of his life or personal liberty except according to procedure established by law. Includes right to health, education, livelihood.", "ipc_equivalent": None},
    "article 21a": {"act": "Constitution of India", "title": "Article 21A — Right to Education", "description": "The State shall provide free and compulsory education to all children of the age of six to fourteen years.", "ipc_equivalent": None},
    "article 22":  {"act": "Constitution of India", "title": "Article 22 — Protection Against Arrest", "description": "A person arrested must be informed of grounds; right to consult a legal practitioner; produced before magistrate within 24 hours.", "ipc_equivalent": None},
    "article 23":  {"act": "Constitution of India", "title": "Article 23 — Prohibition of Traffic in Human Beings", "description": "Traffic in human beings, begar, and other forms of forced labour are prohibited and are punishable offences.", "ipc_equivalent": None},
    "article 24":  {"act": "Constitution of India", "title": "Article 24 — Prohibition of Child Labour", "description": "No child below 14 years shall be employed in any factory, mine or other hazardous employment.", "ipc_equivalent": None},
    "article 25":  {"act": "Constitution of India", "title": "Article 25 — Freedom of Religion", "description": "All persons are equally entitled to freedom of conscience and the right to profess, practise and propagate religion.", "ipc_equivalent": None},
    "article 32":  {"act": "Constitution of India", "title": "Article 32 — Right to Constitutional Remedies", "description": "Right to move the Supreme Court for enforcement of fundamental rights. Supreme Court can issue writs including habeas corpus, mandamus, prohibition, quo warranto, certiorari.", "ipc_equivalent": None},
    "article 44":  {"act": "Constitution of India", "title": "Article 44 — Uniform Civil Code (DPSP)", "description": "Directive Principle: the State shall endeavour to secure for the citizens a Uniform Civil Code throughout the territory of India.", "ipc_equivalent": None},
    "article 51a": {"act": "Constitution of India", "title": "Article 51A — Fundamental Duties", "description": "Eleven fundamental duties of every citizen of India including abiding by the Constitution, promoting harmony, protecting environment, and defending the country.", "ipc_equivalent": None},
    "article 226": {"act": "Constitution of India", "title": "Article 226 — Power of High Courts (Writs)", "description": "High Courts have power to issue orders or writs for enforcement of fundamental rights and for any other purpose.", "ipc_equivalent": None},
    "article 300a": {"act": "Constitution of India", "title": "Article 300A — Right to Property", "description": "No person shall be deprived of his property save by authority of law.", "ipc_equivalent": None},

    # ── Negotiable Instruments Act 1881 ────────────────────────────────────
    "ni act 138": {"act": "Negotiable Instruments Act 1881", "title": "Section 138 — Cheque Bounce", "description": "Dishonour of cheque for insufficiency of funds or if it exceeds the amount arranged. Punishable with up to 2 years or fine up to twice the amount of cheque or both.", "ipc_equivalent": None},
    "ni act 141": {"act": "Negotiable Instruments Act 1881", "title": "Section 141 — Offences by Companies", "description": "Every person in charge of and responsible for the company at time of cheque bounce is deemed guilty.", "ipc_equivalent": None},

    # ── Consumer Protection Act 2019 ───────────────────────────────────────
    "consumer protection":     {"act": "Consumer Protection Act 2019", "title": "Consumer Protection Act 2019", "description": "Protects rights of consumers against defective goods, deficient services, and unfair trade practices. Provides District, State, and National commissions for redressal. E-commerce also covered.", "ipc_equivalent": None},
    "consumer 35":             {"act": "Consumer Protection Act 2019", "title": "Section 35 — Complaint to District Commission", "description": "A complaint can be filed where goods or services worth up to Rs. 1 crore are involved.", "ipc_equivalent": None},

    # ── Right to Information Act 2005 ─────────────────────────────────────
    "rti act":                 {"act": "RTI Act 2005", "title": "Right to Information Act 2005", "description": "Citizens have the right to request information from public authorities. Information must be provided within 30 days.", "ipc_equivalent": None},
    "rti 6":                   {"act": "RTI Act 2005", "title": "Section 6 — Application for Information", "description": "A person seeking information must make a written or electronic request to the Public Information Officer with prescribed fee.", "ipc_equivalent": None},

    # ── POCSO Act 2012 ────────────────────────────────────────────────────
    "pocso 4":  {"act": "POCSO Act 2012", "title": "Section 4 — Penetrative Sexual Assault on Minor", "description": "Penetrative sexual assault on a child. Punishable with rigorous imprisonment not less than 20 years, extendable to life.", "ipc_equivalent": None},
    "pocso 7":  {"act": "POCSO Act 2012", "title": "Section 7 — Sexual Assault on Minor", "description": "Sexual assault other than penetrative on a child. Punishable with 3 to 5 years imprisonment and fine.", "ipc_equivalent": None},
    "pocso 11": {"act": "POCSO Act 2012", "title": "Section 11 — Sexual Harassment of Minor", "description": "Sexual harassment including words, gestures, making a child exhibit body, stalking. Punishable up to 3 years and fine.", "ipc_equivalent": None},

    # ── NDPS Act 1985 ─────────────────────────────────────────────────────
    "ndps 8":  {"act": "NDPS Act 1985", "title": "Section 8 — Prohibition", "description": "No person shall produce, manufacture, possess, sell, transport, or consume narcotic drugs or psychotropic substances except as authorised.", "ipc_equivalent": None},
    "ndps 20": {"act": "NDPS Act 1985", "title": "Section 20 — Punishment for Cannabis", "description": "Possession, sale or purchase of cannabis. Small quantity: up to 1 year. Commercial quantity: 10–20 years rigorous imprisonment.", "ipc_equivalent": None},
    "ndps 21": {"act": "NDPS Act 1985", "title": "Section 21 — Punishment for Manufactured Drugs", "description": "Possession, sale of manufactured drugs like heroin, cocaine. Commercial quantity: 10–20 years.", "ipc_equivalent": None},

    # ── Prevention of Corruption Act 1988 ─────────────────────────────────
    "pc act 7": {"act": "Prevention of Corruption Act 1988", "title": "Section 7 — Accepting Bribe", "description": "Public servant taking gratification other than legal remuneration. Punishable with 3–7 years imprisonment and fine.", "ipc_equivalent": None},

    # ── Domestic Violence Act 2005 ────────────────────────────────────────
    "dv act 12": {"act": "DV Act 2005", "title": "Section 12 — Application to Magistrate", "description": "An aggrieved person can apply to a Magistrate for protection order, residence order, monetary relief, custody relief.", "ipc_equivalent": None},
    "dv act 17": {"act": "DV Act 2005", "title": "Section 17 — Right to Reside in Shared Household", "description": "An aggrieved woman has the right to reside in the shared household regardless of whether she has title or interest in it.", "ipc_equivalent": None},

    # ── SC/ST (Prevention of Atrocities) Act 1989 ─────────────────────────
    "sc st act 3": {"act": "SC/ST (POA) Act 1989", "title": "Section 3 — Specified Atrocities", "description": "Offences committed against SC/ST members: humiliation, assault, sexual exploitation, forcible occupation of land. Punishable with 6 months to 5 years and fine.", "ipc_equivalent": None},

    # ── Motor Vehicles Act 1988 ───────────────────────────────────────────
    "mv act 112": {"act": "Motor Vehicles Act 1988", "title": "Section 112 — Rash Driving on Public Place", "description": "Driving at speed exceeding limit or rash. Punishable with up to Rs. 5000 or 6 months for first offence.", "ipc_equivalent": None},
    "mv act 185": {"act": "Motor Vehicles Act 1988", "title": "Section 185 — Drunken Driving", "description": "Driving under influence of alcohol or drugs. Punishable with 6 months or Rs. 10,000 for first offence; 2 years and Rs. 15,000 for subsequent.", "ipc_equivalent": None},
    "mv act 161": {"act": "Motor Vehicles Act 1988", "title": "Section 161 — Compensation for Hit and Run", "description": "Fixed compensation for victims of hit and run accidents from Solatium Fund.", "ipc_equivalent": None},

    # ── Companies Act 2013 ────────────────────────────────────────────────
    "companies act 447": {"act": "Companies Act 2013", "title": "Section 447 — Fraud", "description": "Fraud involving public interest: imprisonment 3–10 years and fine not less than the amount involved. Fraud not involving public interest: 6 months to 10 years.", "ipc_equivalent": None},
    "companies act 166": {"act": "Companies Act 2013", "title": "Section 166 — Duties of Directors", "description": "Directors must act in good faith, exercise independent judgment, avoid conflicts of interest, and not assign their office.", "ipc_equivalent": None},

    # ── GST ───────────────────────────────────────────────────────────────
    "gst 122": {"act": "CGST Act 2017", "title": "Section 122 — Penalties for Tax Offences", "description": "Supplying goods/services without issue of invoice, or evading tax. Penalty: 100% of tax evaded or tax not paid, min Rs. 10,000.", "ipc_equivalent": None},
    "gst 132": {"act": "CGST Act 2017", "title": "Section 132 — Offences and Penalties (Criminal)", "description": "Issuance of false invoices, availment of fraudulent ITC. Punishable with 1–5 years and fine if tax evaded exceeds Rs. 5 crore.", "ipc_equivalent": None},
}


def lookup_statute(query: str) -> list:
    """
    Look up statutes matching the query string.
    Returns up to 3 matching statute dicts.
    """
    q = query.lower().strip()
    matches = []
    seen    = set()

    # Direct key match (most precise)
    for key, statute in STATUTES.items():
        if key in q and key not in seen:
            matches.append({"key": key, **statute})
            seen.add(key)

    # Partial — all parts of the key found in query
    if len(matches) < 3:
        for key, statute in STATUTES.items():
            if key in seen:
                continue
            parts = key.split()
            if len(parts) >= 2 and all(p in q for p in parts):
                matches.append({"key": key, **statute})
                seen.add(key)

    return matches[:3]
