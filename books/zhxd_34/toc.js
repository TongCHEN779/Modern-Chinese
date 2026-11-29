(function(){var D=[["l","p01.html","序言"],["l","p02.html","第一篇 论所谓官僚政治"],["l","p03.html","第二篇 官僚政治在世界各国"],["l","p04.html","第三篇 中国官僚政治的诸特殊表象"],["l","p05.html","第四篇 中国官僚政治的社会经济基础"],["l","p06.html","第五篇 官僚、官僚阶层内部利害关系及一般官制的精神"],["l","p07.html","第六篇 官僚政治与儒家思想"],["l","p08.html","第七篇 官僚贵族化与门阀"],["l","p09.html","第八篇 支持官僚政治高度发展的第一大杠杆——两税制"],["l","p10.html","第九篇 支持官僚政治高度发展的第二大杠杆——科举制"],["l","p11.html","第十篇 士宦的政治生活与经济生活"],["l","p12.html","第十一篇 农民在官僚政治下的社会经济生活"],["l","p13.html","第十二篇 官僚政治对于中国社会长期停滞的影响"],["l","p14.html","第十三篇 中国官僚政治在现代的转型"],["l","p15.html","第十四篇 传统的旧官僚政治之覆败"],["l","p16.html","第十五篇 新旧官僚政治的推移与转化"],["l","p17.html","第十六篇 新官僚政治的成长"],["l","p18.html","第十七篇 中国官僚政治的前途"],["l","p19.html","王亚南先生学术年表"],["l","p20.html","铲除官僚政治的理论利器"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
