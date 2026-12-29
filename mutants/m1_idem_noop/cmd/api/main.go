package main

import (
	"log"
	"net/http"
	"os"

	"clawhunt.local/quota/internal/quota"
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	svc := quota.NewService()
	log.Printf("quota api listening on :%s", port)
	if err := http.ListenAndServe(":"+port, quota.NewRouter(svc)); err != nil {
		log.Fatal(err)
	}
}
