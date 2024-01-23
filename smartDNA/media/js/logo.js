$(window).load(function() {

     $.ajax({
      url: "/logo_img/",
      type: "GET",
      cache: "false",
      success: function(data) {
          console.log("working");
          var par = document.getElementById('login_img_Div');
        var img = document.createElement('img');
        img.src = data.data;
        par.appendChild(img);
     
      },
      error:function(xhr, ajaxOptions, thrownError) {
          console.log("this is error");
            console.log(xhr.status);
            console.log(thrownError);
                
          }

    });
});
