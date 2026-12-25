import os

from dotenv import load_dotenv
from langchain_core.prompts import PromptTemplate
from langchain_groq import ChatGroq

def main():
    load_dotenv()
    print(os.getenv("GROQ_API_KEY"))
    information="""Elon Musk

Page
Conversation
read out
Edit
View history

Appearance Hide
Writing

Small

Standard

Big
Width

Standard

Wide
Color (beta)

By yourself

Light

Dark
From Wikipedia, the free encyclopedia
Elon Musk
A close-up of Musk's face while giving a speech
Elon Musk in 2023
Birth	Elon Reeve Musk
June 28, 1971 (age  55)
Pretoria , South Africa
Citizenship	
South Africa (1971–present)
Canada (1989–present)
United States (2002–present)
Alma  mater	
Queen's University
University of Pennsylvania [ 1 ] [ 2 ]
Profession	Businessmen, engineers, and investors
Title	
SpaceX CEO
CEO of Tesla Inc.
Neuralink's CEO
Parents	
Errol Musk (father)
My mother
Signature
Elon Musk
Elon Reeve Musk (born June 28, 1971) is a South African-born American businessman, investor, engineer, [ 3 ] and philanthropist . [ 4 ] He is the founder, CEO , [ 5 ] and chief designer of SpaceX . He is the co-founder, CEO and product architect of Tesla Inc. and the co-founder and CEO of Neuralink. In December 2016, he was ranked 21st on Forbes ' list of the world's most powerful people. [ 6 ] As of February 2018, he has a net worth of $20.8 billion and was listed by Forbes as the 53rd richest person in the world. [ 7 ] In January 2021, he became the world's richest person. [ 8 ]

Elon was born in Pretoria and moved to Canada at the age of 17, where he enrolled at Queens University and two years later transferred to the University of Pennsylvania, where he earned a degree in economics from the Wharton School and a degree in physics from the College of Arts and Science. He began his PhD in physics and materials science at Stanford University in 1995, but dropped out after two days to pursue an industrial career. He later founded a web software company called Zip2 , which was acquired by Compaq for $340 million in 1999. He then founded an online payments company, X.com, which was later renamed PayPal, and was acquired by eBay for $1.5 billion in 2002.

In May 2002, Elon founded SpaceX, an aerospace manufacturer and space transportation services company, of which he is CEO and chief designer. In 2003, he founded Tesla Inc., which manufactures electric vehicles and solar panels. Musk serves as CEO and product architect at the company. In 2006, he created SolarCity, a solar energy services company that is now a subsidiary of Tesla, and Musk serves as chairman of the company. In 2015, Elon founded OpenAI, a non-profit company whose mission is to promote friendly artificial intelligence. In July 2016, he co-founded Neuralink, a neurotechnology company focused on the development of brain-computer interfaces, of which he is CEO. In December 2016, Musk founded The Boring Company, an infrastructure and tunnel construction company. [ 9 ]

Early life
Elon Musk was born on June 28, 1971, in Pretoria , South Africa. His mother, Mae Musk, was a model and his father, Errol Musk, was an electromechanical engineer. After his parents divorced, Musk lived mostly with his father.

Since childhood, Elan was an avid reader, and his interest was in technology and computers. At the age of 12, he taught himself computer programming, created a video game called Blaster, and sold it to the magazine PC & Office Technology for $500. [ 10 ]

As a child, Elan was bullied by his peers. Once, a group of boys threw him down the stairs and then beat him until he lost consciousness, at which point Elan had to be hospitalized. [ 11 ]

Education
At the age of 17, he enrolled at Queens University in Ontario, Canada , and two years later transferred to the University of Pennsylvania, where he earned a degree in economics from the Wharton School and a degree in physics from the College of Arts and Sciences. He began a PhD in physics and materials science at Stanford University in 1995, but dropped out after two days to pursue entrepreneurial ambitions in the fields of the Internet. In 2002, he became a U. S. citizen.

References
 Hull, Dana (April 11, 2014). "Timeline: Elon Musk's accomplishments" . Retrieved June 11, 2015 – via Mercury News .
 Zanerhaft, Jaron (2013). "Elon Musk: Patriarchs and Prodigies" . CSQ . C-Suite Quarterly . Retrieved June 11, 2015 .
 https://www.telegraph.co.uk/technology/news/11220326/Elon-Musk-to-launch-fleet-of-internet-satellites.html
 "Archived copy" . Archived from the original on 2015-08-23 . Retrieved 2018-05-12 .
 "Archived copy" . Archived from the original on 2017-03-31 . Retrieved 2018-05-12 . {{cite web}}: Unknown parameter |dead-url=ignored ( |url-status=suggested) ( help )
 https://www.forbes.com/sites/davidewalt/2016/12/14/the-worlds-most-powerful-people-2016/#26ec03f2368d
 https://www.forbes.com/billionaires/list/2/#version:realtime
 "Elon Musk becomes world's richest person as wealth tops $185bn" . BBC . January 7, 2021. Archived from the original on January 8, 2021 . Retrieved January 8, 2021 .
 https://www.biography.com/people/elon-musk-20837159
 https://www.theverge.com/2015/6/9/8752333/elon-musk-blastar-pc-game
 https://www.news24.com/SouthAfrica/News/Bryanston-High-School-saddened-by-Elon-Musk-bullying-20150723
Categories :Pages using Template: Post-nominals with missing parametersPages using infobox person with unknown parametersBiography with signatureCS1 errors: unsupported parameterLiving peopleAmerican billionaireBorn 1971
This page was last edited on 27 April 2025, at 07:28. This work was drawn using Parsoid .
Text is available under the Creative Commons Attribution-ShareAlike License 4.0 ; additional terms may apply. By using this site, you agree to its Terms of Use and Privacy Policy . Wikipedia® is a registered trademark of the non-profit Wikimedia Foundation, Inc."""
    Summary="""given the information{information}, summarize the information in a concise manner."""
    summary_prompt_template=PromptTemplate(input_variables=["information"], template=Summary)
    llm=ChatGroq(model="openai/gpt-oss-20b", api_key=os.getenv("GROQ_API_KEY"))
    chain=summary_prompt_template | llm
    result=chain.invoke(input={"information":information})
    print(result.content)

if __name__ == "__main__":
    main()
