(function(){var D=[["g","目录学发微"],["l","p01.html","前言"],["l","p02.html","一　目录学之意义及其功用"],["l","p03.html","二　目录释名"],["l","p04.html","三　目录书之体制一　篇目"],["l","p05.html","四　目录书之体制二　叙录"],["l","p06.html","五　目录书之体制三　小序"],["l","p07.html","六　目录书之体制四　板本序跋"],["l","p08.html","七　目录学源流考上　周至三国"],["l","p09.html","八　目录学源流考中　晋至隋"],["l","p10.html","九　目录学源流考下　唐至清"],["l","p11.html","十　目录类例之沿革"],["l","p12.html","附录　古今书目分部异同表"],["g","古书通例"],["l","p13.html","前言"],["l","p14.html","绪论"],["l","p15.html","卷一　案著录第一"],["l","p16.html","卷二　明体例第二"],["l","p17.html","卷三　论编次第三"],["l","p18.html","卷四　辨附益第四"],["g","附录"],["l","p19.html","余嘉锡先生学术年表"],["l","p20.html","《目录学发微》述要"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
