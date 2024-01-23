$(window).load(function() {

     $.ajax({
      url: "/chart_data/",
      type: "GET",
      cache: "false",
      success: function(data) {
          console.log("CHart Data Updated");
      },
      error:function(xhr, ajaxOptions, thrownError) {
          console.log("this is error");
            console.log(xhr.status);
            console.log(thrownError);
                
          }

    });
});
