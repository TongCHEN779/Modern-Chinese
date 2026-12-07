(function(){var D=[["l","p01.html","一个人跳舞，刚刚好"],["l","p02.html","题记"],["l","p03.html","童话外的安徒生"],["l","p04.html","饥饿艺术家卡夫卡"],["l","p05.html","沙龙里的普鲁斯特"],["l","p06.html","嚎叫诗人金斯伯格"],["l","p07.html","简·奥斯丁的独身：傲慢，还是偏见？"],["l","p08.html","私奔的乔治·艾略特"],["l","p09.html","艾米莉·狄金森：隐居的修女"],["l","p10.html","艾米莉·勃朗特：爱情荒原里的石楠花"],["l","p11.html","波伏瓦：活出“第一性”的魅力"],["l","p12.html","叔本华：与女人为敌"],["l","p13.html","尼采：悲剧里的诞生"],["l","p14.html","瓦尔登湖畔的梭罗"],["l","p15.html","萨特：让生活与哲学合而为一"],["l","p16.html","温柔的凡·高"],["l","p17.html","勃拉姆斯：控制你的激情"],["l","p18.html","握不住幸福的贝多芬"]];var t=document.querySelector('.toc.side');if(!t)return;var ul=t.querySelector('ul'),cur=t.getAttribute('data-cur'),tp=t.querySelector('template');
D.forEach(function(d){var li=document.createElement('li');
if(d[0]==='g'){li.className='grp';li.textContent=d[1];}
else if(d[0]==='x'){var s=document.createElement('span');s.textContent=d[1];li.appendChild(s);}
else{var a=document.createElement('a');a.href=d[1];a.innerHTML=d[2];li.appendChild(a);
if(d[1]===cur){li.className='cur';a.setAttribute('aria-current','page');if(tp)li.appendChild(tp.content.cloneNode(true));}}
ul.appendChild(li);});})();
