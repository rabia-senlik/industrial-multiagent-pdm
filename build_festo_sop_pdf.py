"""
build_festo_sop_pdf.py
======================
İstasyon 5 Festo EGSL Kızağı İçin Operatör Dostu, Sade ve Standart Türkçe
Bakım ve Arıza Müdahale Kılavuzu (SOP) PDF Dosyasını Üretir.

İçerik:
- BÖLÜM 1: 1. KATMAN ACİL DURUŞ & DONANIM HATALARI (KIRMIZI ALARM - REAKTİF MÜDAHALE)
- BÖLÜM 2: 2. KATMAN KESTİRİMCİ BAKIM & AŞINMA HATALARI (SARI UYARI - PROAKTİF MÜDAHALE)
"""

import os
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# Türkçe Karakter Destekli Arial Font Kaydı
font_dir = "C:/Windows/Fonts"
arial_path = os.path.join(font_dir, "arial.ttf")
arial_bold_path = os.path.join(font_dir, "arialbd.ttf")

pdfmetrics.registerFont(TTFont("Arial", arial_path))
pdfmetrics.registerFont(TTFont("Arial-Bold", arial_bold_path))

OUTPUT_PDF = Path(__file__).parent / "docs" / "festo_egsl" / "festo_egsl_istasyon5_sop.pdf"
OUTPUT_PDF.parent.mkdir(parents=True, exist_ok=True)

def generate_pdf():
    doc = SimpleDocTemplate(
        str(OUTPUT_PDF),
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=32,
        bottomMargin=32
    )

    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        "DocTitle",
        fontName="Arial-Bold",
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#0f172a"),
        alignment=1 # Center
    )
    
    subtitle_style = ParagraphStyle(
        "DocSubTitle",
        fontName="Arial",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#475569"),
        alignment=1
    )

    chapter_red_style = ParagraphStyle(
        "ChapterRed",
        fontName="Arial-Bold",
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#991b1b"),
        spaceBefore=10,
        spaceAfter=4
    )

    chapter_yellow_style = ParagraphStyle(
        "ChapterYellow",
        fontName="Arial-Bold",
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#854d0e"),
        spaceBefore=10,
        spaceAfter=4
    )
    
    h1_style = ParagraphStyle(
        "SectionH1",
        fontName="Arial-Bold",
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=8,
        spaceAfter=4
    )

    body_style = ParagraphStyle(
        "BodyTextCustom",
        fontName="Arial",
        fontSize=9,
        leading=13.5,
        textColor=colors.HexColor("#1e293b")
    )

    bullet_style = ParagraphStyle(
        "BulletCustom",
        fontName="Arial",
        fontSize=9,
        leading=13.5,
        textColor=colors.HexColor("#1e293b"),
        leftIndent=14,
        firstLineIndent=-10
    )

    badge_red_style = ParagraphStyle(
        "BadgeTextRed",
        fontName="Arial-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#991b1b")
    )

    badge_yellow_style = ParagraphStyle(
        "BadgeTextYellow",
        fontName="Arial-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#b45309")
    )

    story = []

    # ----------------------------------------------------
    # BAŞLIK VE GENEL BİLGİLER
    # ----------------------------------------------------
    story.append(Paragraph("FESTO EGSL İSTASYON 5 - OPERATÖR VE BAKIM ARIZA KILAVUZU (SOP)", title_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("Dikey Montaj Ekseni (AXES.Ist5DCYukGe) | Model: Festo EGSL-BS-45-200-3P (562226)", subtitle_style))
    story.append(Spacer(1, 6))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#2563eb"), spaceAfter=8))

    # Bilgi Tablosu
    info_data = [
        [
            Paragraph("<b>İstasyon Adı:</b> İstasyon 5 - DC Yük Geçiş Ekseni", body_style),
            Paragraph("<b>Eksen Tipi:</b> Dikey (Z Ekseni) / Vidalı Kızak", body_style)
        ],
        [
            Paragraph("<b>Kullanılan Strok:</b> 0.0 - 45.98 mm", body_style),
            Paragraph("<b>Nominal Hız:</b> 90.0 mm/sn (Cruise: 88-92 mm/s)", body_style)
        ],
        [
            Paragraph("<b>1. Katman Eşiği (Kırmızı):</b> ErrorCode != 0 / Tork > %25", body_style),
            Paragraph("<b>2. Katman Eşiği (Sarı):</b> Z-Score > 3.0σ (3 Çevrim)", body_style)
        ]
    ]
    info_table = Table(info_data, colWidths=[260, 260])
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f8fafc")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#cbd5e1")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 10))

    # ====================================================
    # BÖLÜM 1: 1. KATMAN ACİL DURUŞ & DONANIM HATALARI (KIRMIZI ALARM)
    # ====================================================
    story.append(Paragraph("🔴 BÖLÜM 1: 1. KATMAN ACİL DURUŞ VE DONANIM ARIZALARI (KIRMIZI ALARM)", chapter_red_style))
    story.append(Paragraph("<i>Bu bölüm, sürücünün arızaya geçtiği (ErrorCode != 0) veya acil duruş (E-Stop/STO) anında operatörün yapacağı ilk müdahaleyi kapsar.</i>", body_style))
    story.append(Spacer(1, 6))

    # HATA 1.1: Sürücü Donanım Hatası / Aşırı Akım / STO
    story.append(Paragraph("HATA MODU: SURUCU_DONANIM_ARIZASI_VE_STO (Sürücü Hatası / Aşırı Akım / STO Tetiklendi)", h1_style))
    story.append(Paragraph("<b>Ekrana Ne Geldi?</b> Ekranda devasa '1. KATMAN KIRMIZI ALARM' rozeti ve ErrorCode != 0 (Örn: 0x4357 Aşırı Akım veya STO Açık). Eksen enerjisi kesildi ve kızak durdu.", body_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Neden Oldu? (Kök Neden):</b> Güvenlik kapısı açılmış, acil stop butonuna basılmış, motor kablosunda kopukluk olmuş veya motor sargılarında aşırı akım/kısa devre oluşmuştur.", body_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Operatörün Yapması Gereken Acil Müdahale Adımları:</b>", body_style))
    story.append(Paragraph("• <b>Adım 1 (E-Stop ve Güvenlik):</b> İstasyon çevresindeki acil duruş butonunun kilitli olup olmadığını ve ışık bariyerinin kesilmediğini kontrol edin.", bullet_style))
    story.append(Paragraph("• <b>Adım 2 (Kablo ve Konnektör):</b> Festo CMMT sürücüsü ile motor arasındaki güç ve enkoder kablolarında gevşeme, ezilme veya kopukluk olup olmadığını gözle inceleyin.", bullet_style))
    story.append(Paragraph("• <b>Adım 3 (Sürücü Sıcaklığı):</b> Sürücü gövdesinde aşırı ısınma veya arıza LED'inin (kırmızı) yanıp söndüğünü kontrol edin.", bullet_style))
    story.append(Paragraph("• <b>Adım 4 (PLC Reset):</b> Güvenlik hattı normale döndükten sonra HMI ekranından 'Eksen Arıza Reset' butonuna basarak sürücüyü tekrar enerjilendirin.", bullet_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Resmi Doküman Referansı:</b> Festo CMMT Sürücü Hata Kodları El Kitabı (ErrorCode & STO Prosedürü)", badge_red_style))
    story.append(Spacer(1, 10))

    # HATA 1.2: Sert Mekanik Sıkışma / Çarpışma
    story.append(Paragraph("HATA MODU: SERT_MEKANIK_SIKISMA_VE_CARPISMA (Mekanik Çarpışma / Aşırı Tork / Takip Hatası Aşımı)", h1_style))
    story.append(Paragraph("<b>Ekrana Ne Geldi?</b> Ekranda 'KIRMIZI ALARM: Sert Mekanik Sıkışma', ActTorque > %25.0 veya ErrorCode 0x4110 (Takip Hatası Aşımı). Kızak yolda kilitlenip kaldı.", body_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Neden Oldu? (Kök Neden):</b> Kızağın 0-46 mm çalışma yoluna sert bir metal parça/civata düşmüş, test fikstürü sıkışmış veya bilyalı vidalı mil kilitlenmiştir.", body_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Operatörün Yapması Gereken Acil Müdahale Adımları:</b>", body_style))
    story.append(Paragraph("• <b>Adım 1 (Zorlamayın):</b> Motoru HMI'dan zorla çalıştırmayı ASLA denemeyin! Sürücü gücünü derhal kesin.", bullet_style))
    story.append(Paragraph("• <b>Adım 2 (Yol Kontrolü):</b> Kızağın hareket hattını (0-46 mm) aydınlatıp bakın; ray arasına yabancı cisim, düşmüş vida veya hatalı basılmış parça sıkışmış mı inceleyin.", bullet_style))
    story.append(Paragraph("• <b>Adım 3 (Mekanik Kurtarma):</b> Sıkışan parçayı dikkatlice çıkarın; motor milini elinizle hafifçe çevirerek sıkışmanın açıldığını teyit edin.", bullet_style))
    story.append(Paragraph("• <b>Adım 4 (Yeniden Sıfırlama - Homing):</b> Eksen referans noktasını kaybettiği için 'Referans Arama (Homing)' prosedürünü güvenli hızda baştan çalıştırın.", bullet_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Resmi Doküman Referansı:</b> 562226.pdf (Sayfa 1: Maksimum Besleme Kuvveti Fx 150 N ve Sıkışma Koruması)", badge_red_style))
    story.append(Spacer(1, 14))

    # ====================================================
    # BÖLÜM 2: 2. KATMAN KESTİRİMCİ BAKIM VE AŞINMA (SARI ALARM)
    # ====================================================
    story.append(Paragraph("🟡 BÖLÜM 2: 2. KATMAN KESTİRİMCİ BAKIM & AŞINMA ANOMALİLERİ (SARI UYARI)", chapter_yellow_style))
    story.append(Paragraph("<i>Bu bölüm, makine tıkır tıkır çalışırken (ErrorCode == 0) henüz durmadan önce yakalanan erken uyarıları kapsar.</i>", body_style))
    story.append(Spacer(1, 6))

    # HATA 2.1: Kılavuz Ray Kirlenmesi
    story.append(Paragraph("HATA MODU: KILAVUZ_RAY_KIRLENMESI (Ray Kirlenmesi ve Yağlanma Arızası)", h1_style))
    story.append(Paragraph("<b>Tespit Kriteri:</b> Kızak yukarı seyrederken (UP_CRUISE) tüm strok (0 - 46 mm) boyunca ölçülen ortalama torkun %12.5 üzerine çıkması ve Z-Score değerinin 3.0σ sınırını art arda 3 iş çevriminde aşması.", body_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Olası Kök Neden:</b> Fabrika ortamındaki metal çapakları, toz partikülleri veya bilyalı ray gresinin kuruması nedeniyle kılavuz ray yüzeyi ve bilyalarında sürtünmenin homojen olarak artması.", body_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Uygulanacak Standart Bakım Adımları:</b>", body_style))
    story.append(Paragraph("• <b>Adım 1 (Emniyet):</b> İstasyon 5 eksenini durdurun, sürücü enerjisini kesin ve LOTO emniyet kilidini uygulayın.", bullet_style))
    story.append(Paragraph("• <b>Adım 2 (Temizlik):</b> Kılavuz ray yüzeyini ve bilyalı mili tüy bırakmayan yumuşak bir bez ile aşındırıcı ve solvent içermeyen hafif endüstriyel temizleyici kullanarak dikkatlice silin.", bullet_style))
    story.append(Paragraph("• <b>Adım 3 (Partikül Kontrolü):</b> Bilyalı ray oluklarında ve uç kapak sileceklerinde talaş veya yabancı cisim kalmadığını kontrol edin.", bullet_style))
    story.append(Paragraph("• <b>Adım 4 (Yağlama):</b> Festo onaylı özel gres olan <b>LUB-KC1 (Parça No: 684474)</b> kullanarak kılavuz ray oluklarına ince bir film tabakası halinde gres sürün. Aşırı yağ basmayın.", bullet_style))
    story.append(Paragraph("• <b>Adım 5 (Manuel Test):</b> Kızağı elinizle yukarı-aşağı hareket ettirerek mekanik akışkanlığın normale döndüğünü hissedin.", bullet_style))
    story.append(Paragraph("• <b>Adım 6 (Doğrulama):</b> Eksen enerjisini verin, 3 test çevrimi çalıştırın ve ekran üzerindeki ortalama torkun tekrar %7.5 bandına indiğini doğrulayın.", bullet_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Resmi Doküman Referansı:</b> 8074718g1.pdf - Sayfa 14 (Cleaning & Maintenance - LUB-KC1 Lubrication)", badge_yellow_style))
    story.append(Spacer(1, 10))

    # HATA 2.2: Lokal Kasıntı ve Eksen Kaçıklığı
    story.append(Paragraph("HATA MODU: LOKAL_KASINTI_VE_EKSEN_KACIKLIGI (Mekanik Kasıntı ve Cıvata Torku)", h1_style))
    story.append(Paragraph("<b>Tespit Kriteri:</b> Torkun tüm yolda değil, sadece belirli bir 5 mm'lik dilimde (örneğin 15.0 - 20.0 mm arasında) aniden %11.0 üzerine fırlaması (Z-Score > 4.0σ) ve o bölgeyi geçtikten sonra tekrar %7.5 seviyesine inmesi.", body_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Olası Kök Neden:</b> Gövde montaj cıvatalarının (M5) dengesiz sıkılması, şasenin termal veya mekanik burulması, ZBH-7 merkezleme bileziğinin tam oturmaması veya o bölgede rayın darbe alması.", body_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Uygulanacak Standart Bakım Adımları:</b>", body_style))
    story.append(Paragraph("• <b>Adım 1 (Görsel Muayene):</b> Kızağı kasıntının olduğu konuma (15-20 mm) getirin; kılavuz ray üzerinde mekanik çizik, ezilme veya çapak olup olmadığını inceleyin.", bullet_style))
    story.append(Paragraph("• <b>Adım 2 (Merkezleme Kontrolü):</b> Montaj yuvasındaki <b>ZBH-7 merkezleme bileziklerinin (Centring Sleeves)</b> yuvasına tam oturduğunu ve eğrilik olmadığını doğrulayın.", bullet_style))
    story.append(Paragraph("• <b>Adım 3 (Cıvata Gevşetme):</b> EGSL gövdesini montaj yüzeyine sabitleyen 4 adet M5 montaj cıvatasını yarım tur gevşeterek gerilimi alın.", bullet_style))
    story.append(Paragraph("• <b>Adım 4 (Torklu Sıkma - 5.9 Nm):</b> Kalibre edilmiş tork anahtarı kullanarak, 4 adet M5 cıvatayı <b>çapraz sırayla ve tam 5.9 Nm</b> sıkma torku ile eşit şekilde sıkın.", bullet_style))
    story.append(Paragraph("• <b>Adım 5 (Paralellik Doğrulama):</b> Kızağı jog modunda yavaş hızda ilgili bölgeden geçirip tork sıçramasının ortadan kalktığını ekrandan teyit edin.", bullet_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Resmi Doküman Referansı:</b> 8074718g1.pdf - Sayfa 8 (Direct Mounting Tightening Torque 5.9 Nm & ZBH-7)", badge_yellow_style))
    story.append(Spacer(1, 10))

    # HATA 2.3: Vidalı Mil Boşluk Artışı (Backlash)
    story.append(Paragraph("HATA MODU: BOSLUK_ARTISI_VE_BACKLASH (Vidalı Mil Bilyalı Somun Aşınması)", h1_style))
    story.append(Paragraph("<b>Tespit Kriteri:</b> Kızak alt referans noktasında durduğunda (act_velo == 0.0 ve Pos: 0.0 mm), yerleşmiş takip hatasının (pos_diff_um) 40.0 µm uyarı eşiğini aşması (Festo katalog sınırı 50.0 µm / 0.05 mm'dir).", body_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Olası Kök Neden:</b> Bilyalı vidalı mil somunu içindeki çelik bilyaların ve helisel kanalların aşınması sonucu mekanik yön değiştirme ölü bölgesinin (reversing backlash) büyümesi.", body_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Uygulanacak Standart Bakım Adımları:</b>", body_style))
    story.append(Paragraph("• <b>Adım 1 (Fiziksel Ölçüm):</b> Kızak duruş pozisyonundayken komparatör saati kızağa dayayın ve elle eksenel yönde itme-çekme yaparak boşluğu mekanik olarak teyit edin.", bullet_style))
    story.append(Paragraph("• <b>Adım 2 (Kaplin Kontrolü):</b> Motor ile vidalı mil arasındaki kaplin sıkma bileziğini kontrol edin; kaplin cıvatalarının gevşemediğinden emin olun.", bullet_style))
    story.append(Paragraph("• <b>Adım 3 (Somun Değişimi):</b> Duruş boşluğu 50 µm sınırını aşıyorsa bilyalı mil somununda geri dönüşsüz aşınma vardır; Festo orijinal vidalı mil ve somun kartuşunu yenisiyle değiştirin.", bullet_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Resmi Doküman Referansı:</b> 562226.pdf - Sayfa 2 (Reversing Backlash Limit 0.05 mm / 50 µm)", badge_yellow_style))
    story.append(Spacer(1, 10))

    # HATA 2.4: Üst Baskı / Yay Sapması
    story.append(Paragraph("HATA MODU: YAY_BASKI_SAPMASI (Fikstür / Test Baskı Yayı Gevşemesi)", h1_style))
    story.append(Paragraph("<b>Tespit Kriteri:</b> Kızağın 45.98 mm üst temas noktasında beklerken tutma torkunun (contact_hold_torque) nominal %5.80 değerinden %3.0'ın altına inmesi veya %9.5'in üzerine çıkması.", body_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Olası Kök Neden:</b> Üstte parçaya basan karşı yay mekanizmasının yorulması/kırılması, fikstüre parça gelmemesi veya tam tersi çift parça sıkışması.", body_style))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Uygulanacak Standart Bakım Adımları:</b>", body_style))
    story.append(Paragraph("• <b>Adım 1 (Fikstür İncelemesi):</b> Kızağı üst duruşta durdurun; test yuvasını ve baskı yaylarını gözle kontrol edin.", bullet_style))
    story.append(Paragraph("• <b>Adım 2 (Yay Deformasyonu):</b> Baskı yayında kırık, kalıcı boy kısalması veya pimlerde sürtünme olup olmadığını inceleyin.", bullet_style))
    story.append(Paragraph("• <b>Adım 3 (Yay Değişimi ve Kalibrasyon):</b> Deforme olmuş baskı yayını standart yedek parça ile değiştirin; ön sıkma mesafesini kumpas ile kalibre edin.", bullet_style))
    story.append(Spacer(1, 3))
    story.append(Paragraph("<b>Resmi Doküman Referansı:</b> İstasyon 5 DC Yük Mekanik Fikstür Yönergesi (Baskı Kuvveti Ayarı)", badge_yellow_style))

    doc.build(story)
    print(f"✅ Temiz Türkçe SOP Kılavuzu (1. Katman Kırmızı + 2. Katman Sarı) oluşturuldu: {OUTPUT_PDF}")

if __name__ == "__main__":
    generate_pdf()
