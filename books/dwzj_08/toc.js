(function(){var D=[["l","p01.html","绪言"],["l","p02.html","第一章 父兄开基立业"],["l","p03.html","第二章 受命于猝然之间"],["l","p04.html","第三章 镇抚山越，讨不从命"],["l","p05.html","第四章 赤壁之战"],["l","p06.html","第五章 北抗曹操"],["l","p07.html","第六章 荆州借还之争"],["l","p08.html","第七章 把刘备的势力赶出荆州"],["l","p09.html","第八章 劝曹操做皇帝 接受曹丕赐封"],["l","p10.html","第九章 夷陵猇亭之战"],["l","p11.html","第十章 决策新变"],["l","p12.html","第十一章 做皇帝"],["l","p13.html","第十二章 固土拓疆"],["l","p14.html","第十三章 吴魏边境的攻防战争"],["l","p15.html","第十四章 巩固权力"],["l","p16.html","第十五章 开发经济"],["l","p17.html","第十六章 实行文化宽容政策"],["l","p18.html","第十七章 诚待将，善用贤能"],["l","p19.html","第十八章 暮年诸失及其最后的岁月"],["l","p20.html","后记"],["l","p21.html","重印后记"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
