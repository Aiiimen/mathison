$(function(){
  animationsOnScroll();
  smoothScroll();
  initThemeToggle();
});

function animationsOnScroll(){
  AOS.init({
    duration: 800,
  });
}

function smoothScroll(){
  $('a[href^="#"]').on('click', function(event){
    var target = $($(this).attr('href'));
    if(target.length){
      event.preventDefault();
      $('html, body').animate({
        scrollTop: target.offset().top
      }, 1000);
    }
  });
}

function initThemeToggle(){
  var savedTheme = localStorage.getItem('theme');
  if(savedTheme === 'dark'){
    document.body.classList.add('dark-mode');
  }

  $('#theme-toggle').on('click', function(){
    document.body.classList.toggle('dark-mode');
    var isDark = document.body.classList.contains('dark-mode');
    localStorage.setItem('theme', isDark ? 'dark' : 'light');
  });
}
