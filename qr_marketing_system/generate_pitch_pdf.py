from fpdf import FPDF

class PitchPDF(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 20)
        self.set_text_color(79, 70, 229) # Indigo
        self.cell(0, 15, 'QRHub SaaS: Business Strategy', 0, 1, 'C')
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font('Arial', 'I', 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f'QRHub SaaS | Page {self.page_no()}', 0, 0, 'C')

    def chapter_title(self, title):
        self.set_font('Arial', 'B', 16)
        self.set_text_color(31, 41, 55) # Dark Slate
        self.cell(0, 10, title, 0, 1, 'L')
        self.ln(2)

    def chapter_body(self, text):
        self.set_font('Arial', '', 12)
        self.set_text_color(55, 65, 81)
        self.multi_cell(0, 8, text)
        self.ln(5)

    def add_section(self, title, problem, solution, workflow, win, summary):
        self.chapter_title(title)
        self.set_font('Arial', 'B', 12)
        self.cell(0, 8, 'The Problem:', 0, 1)
        self.chapter_body(problem)
        
        self.set_font('Arial', 'B', 12)
        self.cell(0, 8, 'The Solution:', 0, 1)
        self.chapter_body(solution)

        self.set_font('Arial', 'B', 12)
        self.cell(0, 8, 'The Workflow:', 0, 1)
        self.chapter_body(workflow)

        self.set_font('Arial', 'B', 12)
        self.cell(0, 8, 'The Win:', 0, 1)
        self.chapter_body(win)

        self.set_fill_color(240, 244, 255)
        self.set_font('Arial', 'B', 12)
        self.cell(0, 10, f'Summary: {summary}', 0, 1, 'L', True)
        self.ln(10)

def generate_pitch():
    pdf = PitchPDF()
    pdf.add_page()

    # Section 1
    pdf.add_section(
        "Idea 1: The Small Shop (The 'AI Waiter')",
        "John's Pizza shop is too busy. He can't answer 10 WhatsApp messages at once while cooking.",
        "John puts a QR Sticker on the table.",
        "When a customer scans it, a friendly AI Assistant (not John) opens on their phone. The AI answers questions like 'Is there gluten-free pizza?' and takes their order.",
        "John only gets one final message on his phone: 'Table 4 wants 2 Pepperoni Pizzas.' He spends his time cooking, not typing.",
        "A free digital waiter that never gets tired."
    )

    # Section 2
    pdf.add_section(
        "Idea 2: The Ad Guy (The 'Smart Poster')",
        "A guy puts Gym posters at the Mall and the Park. He doesn't know which one is actually bringing in people.",
        "He puts QR Sticker A at the Mall and QR Sticker B at the Park.",
        "He sees 100 people scanned at the Mall and 0 at the Park. He also 'tags' their phones so they see Gym ads on Instagram later.",
        "He tells the Gym owner: 'Stop wasting money on the Park! Let's put all our posters in the Mall.'",
        "A GPS for your posters - it tells you exactly where your money is being made."
    )

    # Section 3
    pdf.add_section(
        "Idea 3: The Factory (The 'Real Deal' Checker')",
        "A factory makes Headphones and sells them to a big store. They have no idea who is buying them, and sometimes people sell 'fake' versions of their headphones.",
        "They put a Security QR Sticker inside every box that says: 'Scan to check if this is real and get a warranty.'",
        "The customer scans it. The screen says: 'Verified! This is a Real Product.' Then, the customer types their Email to get the warranty.",
        "The factory now has a list of 1,000 customer emails to sell to later, and they've stopped people from selling fakes.",
        "A way for the maker to talk to the buyer and prove their product is genuine."
    )

    pdf.add_page()
    pdf.chapter_title("Subscription Plans")
    
    pdf.set_font('Arial', 'B', 14)
    pdf.cell(0, 10, '1. THE STARTER ($29/mo)', 0, 1)
    pdf.chapter_body("Designed for small shops like John's Pizza. Includes 1 Smart QR, the AI Waiter assistant, and basic hour-by-hour scan analytics.")

    pdf.cell(0, 10, '2. THE GROWTH ($79/mo)', 0, 1)
    pdf.chapter_body("Designed for Ad Agencies. Includes 10 campaigns, Ad Retargeting (Meta/Google Pixel integration), and one-click PDF Performance Reports.")

    pdf.cell(0, 10, '3. THE PRO / ENTERPRISE ($249/mo)', 0, 1)
    pdf.chapter_body("Designed for Factories. Includes Unlimited Campaigns, Batch Verification for genuine products, and advanced Customer Data (Lead) Capture.")

    pdf.output('QRHub_SaaS_Pitch.pdf')
    print("PDF Generated: QRHub_SaaS_Pitch.pdf")

if __name__ == "__main__":
    generate_pitch()
