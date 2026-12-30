"""Ana sayfa SEO içeriğinin başlangıç değerleri (migration 0005 ve HomeSeoContent.load() kullanır).

Bunlar sitenin o günkü canlı metinleridir. Sonraki değişiklikler Admin -> "Ana sayfa SEO içeriği"nden yapılır;
bu dosyayı düzenlemek canlı siteyi DEĞİŞTİRMEZ.
"""

DEFAULT_CONTENT = {'seo_title': 'Toptan Yapay Çiçek ve Yapay Çiçek Alımı | ASPIZ FLOWERS',
 'meta_description': 'ASPIZ FLOWERS, işletmeler için toptan yapay çiçek ve toptan yapay bitki tedariki '
                     'sunar. Geniş ürün çeşitlerini inceleyin, toplu alım ihtiyaçlarınız için teklif alın.',
 'primary_keyword': 'toptan yapay çiçek',
 'h1': 'Toptan Yapay Çiçek ve Yapay Bitki Tedarikçisi | ASPIZ FLOWERS',
 'h1_accent': 'Yapay Çiçek',
 'lead': '<strong>ASPIZ FLOWERS</strong>, <mark>İstanbul İSTOÇ</mark>’ta yapay çiçek, yapay bitki ve '
         'dekoratif yeşillik ürünleri sunar. <strong>Toptan yapay çiçek</strong> arayan çiçekçiler, '
         'dekorasyon ve organizasyon firmaları ile yeniden satış yapan işletmeler; çiçek demetlerinden '
         'sarkıt bitkilere, aranjmanda kullanılabilecek parçalardan yapay ağaç seçeneklerine uzanan ürün '
         'gruplarını bir arada inceleyebilir. Sitede bazı ürünler için adetli alıma yönelik teklif bilgileri '
         'de yer alır. Böylece ürün çeşitlerini araştıran işletmeler, ihtiyaç duydukları miktarı da '
         'değerlendirmeye katabilir.',
 'groups_h2': 'Ticari Kullanıma Göre Ürün Grupları',
 'groups_h2_accent': 'Ürün Grupları',
 'groups_intro': 'ASPIZ FLOWERS’ın ürün yelpazesi, tek bir kategoriye odaklanmadan çiçek, bitki ve aranjman '
                 'parçalarını bir araya getirir. Aşağıdaki gruplar, işletmelerin aradıkları ürün tipini '
                 'genel hatlarıyla görmesi içindir; her modelin özellikleri kendi ürün bilgisinde yer alır.',
 'sections': [{'heading': 'Toptan Yapay Çiçek Modelleri ve Çeşitleri',
               'body': 'Ticari alımlarda ürün yelpazesi, yalnızca farklı çiçek adlarının bulunmasından '
                       'ibaret değildir. Bir <em>çiçekçi</em> için demet halinde kullanılabilecek modeller '
                       'öne çıkarken, bir mağaza ya da dekorasyon firması farklı renk ve formları birlikte '
                       'değerlendirmek isteyebilir. ASPIZ FLOWERS’ın ürünleri arasında gül, karanfil, '
                       'kasımpatı ve papatya görünümlü çiçeklerin yanı sıra buket ve aranjmanlarda '
                       'kullanılabilen başka demetler de bulunur.\n'
                       '\n'
                       'Bu çeşitlilik, işletmelerin tek bir ürün tipine bağlı kalmadan kendi çalışmalarına '
                       'uygun seçeneklere bakmasını sağlar. Toplu alım planlayanlar için ürünün dal veya '
                       'demet yapısı, ölçüsü ve içeriği önemlidir; aynı çiçek türü farklı modellerde '
                       'sunulabilir. Bu nedenle toptan yapay çiçek çeşitlerini işletmenin hazırladığı ürün '
                       'veya düzenleme bağlamında incelemek daha anlamlıdır.'},
              {'heading': 'Toptan Yapay Bitki, Yeşillik ve Sarmaşık',
               'body': 'Yapay çiçek tedariği çoğu işletme için çiçek demetleriyle sınırlı kalmaz. Buketlerde '
                       'kullanılan yeşillikler, sarkıt formdaki bitkiler ve mekân düzenlemesine yönelik daha '
                       'büyük ürünler de aynı ürün planının parçası olabilir. ASPIZ FLOWERS’ın sitesinde '
                       'yapay yaprak demetleri ve sarkıt bitki örnekleri yer alır; ürün yelpazesi yapay ağaç '
                       've aranjmanla ilişkili seçenekleri de kapsar.\n'
                       '\n'
                       'Bu ürün grupları farklı ticari ihtiyaçlara karşılık gelir. Çiçekçiler demetleri '
                       'tamamlayacak yeşilliklere, <strong>organizasyon firmaları</strong> birden fazla '
                       'düzenlemede kullanılabilecek çiçek ve bitki formlarına, mağazalar ise '
                       'sergileyecekleri ürünlerle uyumlu dekoratif seçeneklere yönelebilir. Çiçek, bitki ve '
                       'tamamlayıcı parçaların birlikte bulunması, işletmelerin ürün tedariğini kendi '
                       'kullanım alanlarına göre ele almasına yardımcı olur.'},
              {'heading': 'İşletmeler İçin Toptan Yapay Çiçek Tedariki',
               'body': 'ASPIZ FLOWERS’ın ürün yelpazesi, çiçekçilerden <strong>dekorasyon ve organizasyon '
                       'firmalarına</strong>, mağazalardan <strong>yeniden satış yapan işletmelere</strong> '
                       'kadar farklı ticari alıcıların inceleyebileceği seçenekler içerir. Bu işletmelerin '
                       'alım amacı aynı değildir: Kimi hazırladığı buketlerde kullanmak üzere demet arar, '
                       'kimi satışa sunacağı modelleri karşılaştırır, kimi de belirli bir dekorasyon '
                       'çalışması için çiçek ve yeşilliği birlikte değerlendirir.\n'
                       '\n'
                       'Bu nedenle toptan ürün tedariğinde ürün adı kadar alım miktarı ve kullanım amacı da '
                       'belirleyicidir. ASPIZ FLOWERS sitesindeki bazı ürünlerde görülen adet ve teklif '
                       'bilgileri, <strong>toplu yapay çiçek alımı</strong> araştıran işletmelere ürünleri '
                       'ticari alım açısından inceleme imkânı verir. Bir <strong>toptan yapay çiçek '
                       'tedarikçisi</strong> arayan alıcı için önemli olan, ihtiyacına uygun ürün gruplarını '
                       've sunulan ürün bilgilerini açık biçimde görebilmektir.\n'
                       '\n'
                       'Adetli alımlarda da her işletme aynı modele yönelmek zorunda değildir. Çiçekçi '
                       'belirli demetleri tekrar eden çalışmalarında kullanabilir; yeniden satış yapan bir '
                       'mağaza ise farklı çiçek türlerini ürün yelpazesine göre değerlendirebilir. ASPIZ '
                       'FLOWERS’ın çiçek ve bitki seçenekleri, bu farklı B2B alım amaçlarına göre '
                       'incelenebilecek bir ürün çerçevesi sunar.'},
              {'heading': 'İstanbul İSTOÇ’ta Yapay Çiçek',
               'body': 'ASPIZ FLOWERS’ın <strong>İstanbul İSTOÇ</strong>’ta faaliyet göstermesi, İstanbul '
                       'toptan yapay çiçek seçeneklerini araştıran işletmeler için somut bir konum '
                       'bilgisidir. Yerel bir yapay çiçek toptancısı arayan alıcılar, markanın ürünlerini ve '
                       'konumunu birlikte değerlendirebilir.\n'
                       '\n'
                       'İSTOÇ’ta yapay çiçek araştıran bir işletmenin ihtiyacı yalnızca tek bir çiçek '
                       'modelinden oluşmayabilir. Buket için demet, düzenleme için yeşillik veya farklı bir '
                       'ticari kullanım için sarkıt bitki arayabilir. ASPIZ FLOWERS’ın ürün grupları, bu '
                       'ihtiyaçların aynı marka kapsamında incelenmesini sağlar; her ürünün özellikleri ve '
                       'adet bilgileri ise ilgili ürün üzerinden değerlendirilmelidir.'}],
 'groups': [{'title': 'Yapay gül',
             'description': 'Gül demetleri, çiçekçilerin buketlerinde ve mağazaların satışa sunduğu ürünler '
                            'arasında değerlendirilebilir.',
             'keywords': 'gül, gul'},
            {'title': 'Yapay karanfil',
             'description': 'Karanfil modelleri, farklı çiçek türlerini ürün yelpazesinde bulundurmak '
                            'isteyen işletmeler için bir seçenektir.',
             'keywords': 'karanfil'},
            {'title': 'Yapay kasımpatı',
             'description': 'Kasımpatı demetleri, daha dolgun çiçek formları aranan buket ve aranjmanlarda '
                            'kullanılabilir.',
             'keywords': 'kasımpatı, kasimpati'},
            {'title': 'Yapay papatya',
             'description': 'Yapay papatya ürünleri, demet veya çiçek başı gibi farklı formlarla ürün '
                            'çeşitliliğine katkı sağlar.',
             'keywords': 'papatya'},
            {'title': 'Yapay yeşillik',
             'description': 'Yaprak ve yeşillikler, çiçek demetlerini tamamlayan veya dekoratif '
                            'düzenlemelerde kullanılan ürünlerdir.',
             'keywords': 'yeşillik, yesillik, yaprak'},
            {'title': 'Yapay sarmaşık',
             'description': 'Sarkıt formdaki bitkiler, çiçek demetlerinden farklı bir görünüm gerektiren '
                            'dekoratif çalışmalara yöneliktir.',
             'keywords': 'sarmaşık, sarmasik, sarkıt, sarkit'},
            {'title': 'Yapay ağaç',
             'description': 'Ağaç formundaki seçenekler, buketlerden ziyade mekân düzenlemesi için '
                            'değerlendirilen ürün grubudur.',
             'keywords': 'ağaç, agac, ağac'},
            {'title': 'Aranjman ürünleri',
             'description': 'Çiçek ve bitkilerin yanında, aranjman yapımında kullanılabilecek sap gibi '
                            'yardımcı parçalar da ürün yelpazesinde yer alır.',
             'keywords': 'aranjman'}]}
